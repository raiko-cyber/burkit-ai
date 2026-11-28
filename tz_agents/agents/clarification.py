"""Агент уточняющих вопросов: превращает найденные дефекты в конкретные вопросы заказчику
с вариантами ответа, а после ответов закрывает соответствующие дефекты."""
from __future__ import annotations

import hashlib
import re

from ..models import DOC, SEVERITIES, SEVERITY_ORDER, ClarifyingQuestion, Criterion as C, Document, Finding
from ..textutil import norm, short
from .base import LLM_SYSTEM_BASE, render_document

TIME_W = r"быстр|оперативн|своевременн|разумн\w* срок"
AVAIL_W = r"высок\w* доступн|надежн|стабильн|отказоустойчив"
UX_W = r"удобн|интуитивн|понятн|прост"
PERF_W = r"производител|эффективн|оптимальн|масштабир"

OPTIONS = {
    "time": ["не более 1 с", "не более 2 с для 95% запросов", "не более 5 с"],
    "avail": ["99,5% в месяц", "99,9% в месяц", "99,95% в месяц"],
    "ux": ["целевой сценарий — не более 3 шагов", "оценка SUS ≥ 75 на тесте с 5 пользователями", "соответствие UI-гайду банка"],
    "perf": ["300 операций/с в пик", "1 000 операций/с в пик", "рост нагрузки ×3 без деградации"],
    "notify": ["push-уведомление", "SMS", "push, при недоставке — SMS", "e-mail"],
    "fix": ["Да, исправим в ТЗ", "Нет — есть обоснование (напишу)"],
    "scope": ["Да, нужно — опишем сценарии", "Нет, вне рамок проекта", "Обеспечивается другой системой банка"],
}

ASK_SCHEMA = {
    "type": "object",
    "properties": {"questions": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "req_id": {"type": "string"},
            "criterion": {"type": "string", "enum": C.ALL},
            "severity": {"type": "string", "enum": SEVERITIES},
            "question": {"type": "string"},
            "why": {"type": "string"},
            "options": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["req_id", "criterion", "severity", "question", "why", "options"],
        "additionalProperties": False}}},
    "required": ["questions"], "additionalProperties": False,
}


def _qid(*parts: str) -> str:
    return "Q-" + hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:6].upper()


def _quoted(msg: str) -> str:
    m = re.search(r"«([^»]+)»", msg)
    return m.group(1) if m else ""


class ClarificationAgent:
    name = "clarification"
    title = "Агент уточняющих вопросов"

    def __init__(self, max_questions: int = 60):
        self.max_questions = max_questions

    # ---------------- правила -----------------
    def generate(self, doc: Document, findings: list[Finding]) -> list[ClarifyingQuestion]:
        qs: dict[str, ClarifyingQuestion] = {}

        def add(q: ClarifyingQuestion, ref: list[str]):
            if q.id in qs:
                if ref not in qs[q.id].refs:
                    qs[q.id].refs.append(ref)
                if SEVERITY_ORDER[q.severity] > SEVERITY_ORDER[qs[q.id].severity]:
                    qs[q.id].severity = q.severity
                return
            q.refs = [ref]
            qs[q.id] = q

        for f in findings:
            ref = [f.req_id, f.criterion, f.key]
            q = self._from_finding(doc, f)
            if q is not None:
                add(q, ref)

        out = sorted(qs.values(), key=lambda q: (-SEVERITY_ORDER[q.severity], q.req_id == DOC, q.req_id))
        return out[: self.max_questions]

    def _from_finding(self, doc: Document, f: Finding) -> ClarifyingQuestion | None:
        req = doc.req(f.req_id)
        rid = f.req_id
        where = f"В требовании {rid}" if req else "В ТЗ"
        quote = f" («{short(req.text, 110)}»)" if req else ""
        t = norm(req.text) if req else ""
        mk = lambda key, question, why, options: ClarifyingQuestion(
            id=_qid(rid if not key.startswith("conflict") else key, key), question=question, why=why,
            options=options, severity=f.severity, criterion=f.criterion, req_id=rid, source=f.source)

        k = f.key or ""
        if k.startswith("conflict-"):
            m = re.search(r"«([^»]+)»: (.+?)\. Конфликтует", f.message)
            param, listing = (m.group(1), m.group(2)) if m else ("параметр", "")
            values = [v.split(": ", 1)[1] for v in listing.split("; ") if ": " in v]
            ids = [v.split(": ", 1)[0] for v in listing.split("; ") if ": " in v]
            opts = [f"{v} (как в {i})" for i, v in zip(ids, values)] + ["Оба верны — для разных случаев (уточню каких)"]
            return ClarifyingQuestion(
                id=_qid(k, *sorted(ids)), severity=f.severity, criterion=f.criterion, req_id=ids[0] if ids else rid,
                question=f"Для параметра «{param}» в ТЗ указаны разные значения: {listing}. Какое значение верное?",
                why="Разработчики и тестировщики реализуют разные значения — ошибка попадёт в продукт.",
                options=opts, source=f.source)
        if k == "weak-word" or (f.criterion == C.AMBIGUITY and _quoted(f.message)):
            word = _quoted(f.message) or "формулировка"
            if re.search(TIME_W, t):
                opts, ask = OPTIONS["time"], "Какое измеримое время подразумевается?"
            elif re.search(AVAIL_W, t):
                opts, ask = OPTIONS["avail"], "Какой целевой уровень доступности?"
            elif re.search(UX_W, t):
                opts, ask = OPTIONS["ux"], "По какому измеримому критерию проверить удобство?"
            elif re.search(PERF_W, t):
                opts, ask = OPTIONS["perf"], "Какое целевое значение производительности?"
            elif "необходимост" in word or "возможност" in word:
                opts, ask = ["Опишу условие", "Всегда выполнять", "Решение принимает оператор"], "При каком именно условии выполняется действие и кто это решает?"
            else:
                opts, ask = ["Укажу конкретное значение"], "Что конкретно имеется в виду?"
            return mk("measure", f"{where}{quote} используется «{word}». {ask}",
                      "Неизмеримую формулировку нельзя однозначно реализовать и проверить тестом.", opts)
        if k == "notify-channel":
            return mk(k, f"{where}{quote} указано уведомление клиента. Через какой канал, в какой срок и с каким текстом?",
                      "Без канала и срока уведомление реализуют по-разному, а 161-ФЗ / Закон РК о платежах требуют информировать клиента.",
                      OPTIONS["notify"])
        if k == "not-measurable":
            return mk("measure", f"{where}{quote} нет измеримого критерия приёмки. Какая метрика, целевое значение и условия измерения?",
                      "Без критерия приёмки требование невозможно проверить на испытаниях.",
                      OPTIONS["time"] if re.search(TIME_W, t) else OPTIONS["avail"] if re.search(AVAIL_W, t)
                      else OPTIONS["perf"] if re.search(PERF_W, t) else OPTIONS["ux"] if re.search(UX_W, t) else ["Укажу метрику и значение"])
        if k == "tbd":
            return mk(k, f"{where}{quote} значение не определено (TBD / «позже»). Можете зафиксировать его сейчас или назвать ответственного и срок?",
                      "Незакрытое TBD блокирует разработку и оценку сроков.",
                      ["Зафиксирую значение сейчас", "Определит владелец продукта до старта разработки", "Вынести в следующий релиз"])
        if k == "open-list":
            return mk(k, f"{where}{quote} перечень не закрыт («и т.д.»). Перечислите все элементы полностью.",
                      "Открытый перечень каждый понимает по-своему.", ["Перечислю полностью", "Сошлюсь на справочник (укажу какой)"])
        if k == "atomicity":
            return mk(k, f"{where}{quote} объединено несколько функций. Разделим их на отдельные требования? Какие обязательны в первом релизе?",
                      "Неатомарное требование сложно оценить, реализовать по частям и протестировать.",
                      ["Да, разделить — все функции в первом релизе", "Да, разделить — часть функций позже", "Оставить как есть"])
        if k == "dangling-ref":
            ref = re.search(r"требование (\S+?)\.", f.message)
            return mk(k, f"{where} есть ссылка на {ref.group(1) if ref else 'несуществующее требование'}, которого нет в ТЗ. Где описан этот порядок?",
                      "Висячая ссылка = потерянное требование.", ["Добавим требование", "Ссылка ошибочна — исправим", "Описано в другом документе (укажу)"])
        if k == "dup-id":
            return mk(k, f"Два разных требования имеют ID {req.duplicate_of if req else rid}. Присвоить второму новый ID?",
                      "Дубль ID ломает трассировку к задачам и тестам.", ["Да, присвоить новый ID", "Это одно требование — объединить"])
        if k == "no-id":
            return mk(k, f"{where}{quote} нет идентификатора. Какой ID присвоить?",
                      "Без ID требование нельзя связать с задачами и тестами.", ["Присвоить следующий свободный ID"])
        if k == "insecure":
            return mk(k, f"{where}{quote}: {f.message} Согласны заменить решение на безопасное: {f.recommendation}",
                      f"Риск безопасности ({f.reference}).", OPTIONS["fix"])
        if f.criterion == C.COMPLIANCE and req is not None:
            return mk(k or "compliance", f"{where}{quote}: {f.message} Подтверждаете изменение требования? ({f.reference})",
                      "Нарушение нормы — риск штрафа и запрета операций.", OPTIONS["fix"])
        if f.criterion == C.COMPLIANCE:
            name = re.sub(r"^Не (отражено|установлен) [^:]*: ", "", f.message).rstrip(".")
            return mk(k, f"Как в системе обеспечивается требование «{name}» ({f.reference})?",
                      "Норма применима к проекту, но в ТЗ не отражена.",
                      ["Добавим требование в ТЗ", "Обеспечивается другой системой банка (укажу какой)", "Не применимо (обосную)"])
        if f.criterion in (C.NFR, C.SECURITY) and req is None:
            name = re.sub(r"^Не заданы требования: ", "", f.message).rstrip(".")
            return mk(k, f"Какие целевые требования к аспекту «{name}»?", "Без нефункциональных требований невозможно спроектировать и принять систему.",
                      ["Укажу значения", "Использовать стандарт банка (укажу)", "Не требуется (обосную)"])
        if f.criterion == C.COMPLETENESS and req is None:
            name = re.sub(r"^(Не описан обязательный для домена «[^»]+» аспект|Отсутствует раздел ТЗ): ?", "", f.message).strip(" .«»")
            return mk(k, f"Нужно ли описать «{name}»? Если да — какие основной и ошибочные сценарии?",
                      "Неописанный сценарий реализуют «как получится» или не реализуют вовсе.", OPTIONS["scope"])
        if req is not None:
            rec = f" Предлагаем: {f.recommendation.rstrip('.')}." if f.recommendation else ""
            return mk(k or f.criterion, f"{where}{quote}: {f.message.rstrip('.')}.{rec} Согласны?",
                      f"Критерий: {f.criterion}.", ["Да, исправим по рекомендации", "Уточню иначе (напишу свой вариант)",
                                                    "Нет — есть обоснование"])
        return None

    # ---------------- LLM -----------------
    def llm_questions(self, doc: Document, existing: list[ClarifyingQuestion], llm) -> list[ClarifyingQuestion]:
        system = LLM_SYSTEM_BASE + (
            "\n\nТВОЯ РОЛЬ: бизнес-аналитик, готовящий уточняющие вопросы заказчику по ТЗ. Задай только те вопросы, "
            "без ответа на которые требование нельзя однозначно реализовать или проверить. Каждый вопрос — конкретный, "
            "со ссылкой на требование, с 2–4 вариантами ответа. Не повторяй вопросы из списка <already_asked>. "
            "Не больше 10 вопросов, самые важные первыми.")
        asked = "\n".join(f"- {q.req_id}: {q.question}" for q in existing)
        user = render_document(doc, full_text=True) + f"\n\n<already_asked>\n{asked}\n</already_asked>\n\nВерни вопросы в формате JSON."
        data = llm.json(system, user, ASK_SCHEMA)
        ids = doc.ids
        out = []
        for item in data.get("questions", [])[:10]:
            rid = item["req_id"] if item["req_id"] in ids else DOC
            out.append(ClarifyingQuestion(
                id=_qid("llm", rid, item["question"]), question=item["question"], why=item["why"],
                options=item["options"][:4], severity=item["severity"], criterion=item["criterion"],
                req_id=rid, refs=[[rid, item["criterion"], ""]] if rid != DOC else [], source="llm"))
        return out

    # ---------------- ответы -----------------
    @staticmethod
    def apply_answers(questions: list[ClarifyingQuestion], findings: list[Finding],
                      answers: dict[str, str]) -> tuple[list[Finding], list[Finding]]:
        """Дефекты, на вопросы по которым заказчик ответил, считаются закрытыми уточнением."""
        closed_refs = []
        for q in questions:
            a = (answers.get(q.id) or "").strip()
            if a:
                q.answer = a
                closed_refs += [(r[0], r[1], r[2], a) for r in q.refs]
        kept, resolved = [], []
        for f in findings:
            hit = next((a for rid, crit, key, a in closed_refs
                        if rid == f.req_id and crit == f.criterion and (rid != DOC or key == f.key)), None)
            if hit is None:
                kept.append(f)
            else:
                f.critic_note = (f.critic_note + " " if f.critic_note else "") + f"Закрыто уточнением заказчика: «{hit}»."
                resolved.append(f)
        return kept, resolved
