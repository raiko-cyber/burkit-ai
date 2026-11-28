"""Агент непротиворечивости: конфликт числовых параметров и терминологии."""
from __future__ import annotations

import re
from collections import defaultdict

from ..models import Criterion as C
from ..textutil import extract_quantities, human_time, norm
from .base import Agent

# (ключ, название, шаблон, размерность)
CONCEPTS = [
    ("single_limit", "лимит на одну операцию",
     r"разов\w* лимит|лимит\w* (на )?(одн\w* )?(операц|перевод)|максимальн\w* сумм\w* (одного |одной )?(перевод|операц|платеж)", "rub"),
    ("daily_limit", "суточный лимит", r"суточн\w* лимит|лимит\w* в (сутки|день)", "rub"),
    ("monthly_limit", "месячный лимит", r"месячн\w* лимит|лимит\w* в месяц", "rub"),
    ("response_time", "время ответа", r"врем\w* (ответа|отклика|обработки)|таймаут|тайм-аут|timeout|latency", "time"),
    ("otp_ttl", "срок действия одноразового кода",
     r"(одноразов\w* код|\botp\b|код\w* подтвержден|\bкод\b)[^.]{0,60}(действ|истека|жизн)|(действ\w*|действител\w*)[^.]{0,40}(\bкод|otp)", "time"),
    ("availability", "доступность", r"доступност|uptime|\bsla\b", "percent"),
    ("retention", "срок хранения", r"\bхран\w*", "time"),
    ("rto", "RTO", r"\brto\b|врем\w* восстановлен", "time"),
    ("rpo", "RPO", r"\brpo\b", "time"),
    ("session", "тайм-аут сессии", r"сесси\w*[^.]{0,60}(неактивн|бездейств)", "time"),
    ("attempts", "число попыток", r"попыт", None),
]

TERM_GROUPS = [
    ("terms-client", "клиент", [r"\bклиент\w*", r"\bпользовател\w*", r"\bабонент\w*", r"\bзаявител\w*", r"\bзаемщик\w*"]),
    ("terms-transfer", "перевод", [r"\bперевод\w*", r"\bтрансфер\w*"]),
]


def _fmt(v: float, dim: str | None) -> str:
    if dim == "rub":
        return f"{v:,.0f} ₽".replace(",", " ")
    if dim == "kzt":
        return f"{v:,.0f} ₸".replace(",", " ")
    if dim == "time":
        return human_time(v)
    if dim == "percent":
        return f"{v:g}%"
    return f"{v:g}"


class ConsistencyAgent(Agent):
    name = "consistency"
    title = "Агент непротиворечивости"
    description = "Сравнивает одинаковые параметры (лимиты, сроки, время ответа) в разных разделах и единообразие терминов."
    criteria = [C.CONSISTENCY]
    llm_focus = ("Найди противоречия между требованиями: разные значения одного параметра (лимиты, "
                 "сроки, время ответа, статусы), взаимоисключающие правила, расхождения с глоссарием, "
                 "разные термины для одной сущности. Для каждого противоречия укажи ОБА требования "
                 "отдельными дефектами с одинаковым описанием.")

    def analyze(self, doc):
        out = []
        values = defaultdict(list)  # concept -> [(req, value, raw)]
        for r in doc.requirements:
            t = norm(r.text)
            for key, title, pat, dim in CONCEPTS:
                if not re.search(pat, t):
                    continue
                for q in extract_quantities(t):
                    money = dim == "rub" and q["dim"] in ("rub", "kzt")  # денежные параметры: рубли или тенге
                    if (dim is None and q["dim"] in (None, "rate")) or q["dim"] == dim or money:
                        values[key].append((r, q["value"], q["raw"], q["dim"] if money else dim))
                        break
        titles = {k: t for k, t, _, _ in CONCEPTS}
        for key, items in values.items():
            distinct = {round(v, 6) for _, v, _, _ in items}
            if len(distinct) < 2:
                continue
            listing = "; ".join(f"{r.id}: {_fmt(v, d)}" for r, v, _, d in items)
            for r, v, raw, d in items:
                others = ", ".join(o.id for o, ov, _, _ in items if o.id != r.id and round(ov, 6) != round(v, 6))
                if not others:
                    continue
                out.append(self.finding(
                    C.CONSISTENCY, "high",
                    f"Противоречие параметра «{titles[key]}»: {listing}. Конфликтует с {others}.",
                    r, recommendation="Согласуйте единое значение с владельцем продукта и вынесите параметр в "
                                      "справочник/таблицу настроек, ссылаясь на неё из требований.",
                    key=f"conflict-{key}", confidence=0.8))
        text = norm(doc.full_text)
        for key, title, pats in TERM_GROUPS:
            used = [p for p in pats if re.search(p, text)]
            req_used = {p for p in pats for r in doc.requirements if re.search(p, norm(r.text))}
            if len(req_used) >= 2:
                names = ", ".join("«" + re.sub(r"\\[bw]|\*", "", p).strip() + "»" for p in used)
                out.append(self.finding(
                    C.CONSISTENCY, "low",
                    f"Для понятия «{title}» в требованиях используются разные термины: {names}.",
                    recommendation="Используйте единый термин из глоссария во всех требованиях.",
                    key=key, confidence=0.6))
        return out
