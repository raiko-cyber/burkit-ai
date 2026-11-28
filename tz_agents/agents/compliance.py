"""Compliance-агент: применимость НПА и покрытие обязательных контролей (с RAG по базе знаний)."""
from __future__ import annotations

import re

from .. import kb
from ..models import Criterion as C
from ..textutil import extract_quantities, human_time, norm
from .base import Agent


KZ_MARKERS = r"тенге|₸|\bкзт\b|\bkzt\b|казахстан|\bрк\b|\bнбрк\b|национальн\w* банк\w* республики казахстан|\bаррфр\b|\bафм\b|\bиин\b|удостоверени\w* личност|\bегов\b|egov|\bцон\b"
RU_MARKERS = r"₽|\bруб|\bрф\b|российск|банк\w* росси|\bцб рф\b|\bнспк\b|\bсбп\b|госуслуг|\bесиа\b|росфинмониторинг|\bснилс\b"


def detect_jurisdiction(text: str) -> set[str]:
    """Определяет юрисдикцию ТЗ по признакам; международные стандарты применяются всегда."""
    kz = len(re.findall(KZ_MARKERS, text))
    ru = len(re.findall(RU_MARKERS, text))
    if kz and kz >= ru:
        return {"KZ", "INTL"}
    if ru:
        return {"RU", "INTL"}
    return {"RU", "KZ", "INTL"}  # признаков нет — проверяем по обеим базам


JURISDICTION_RU = {"RU": "Российская Федерация", "KZ": "Республика Казахстан", "INTL": "международные стандарты"}


class ComplianceAgent(Agent):
    name = "compliance"
    title = "Compliance-агент"
    description = ("Определяет юрисдикцию (РФ / РК) и применимые НПА (РФ: 115-ФЗ, 161-ФЗ, 152-ФЗ, 683-П, ГОСТ Р 57580.1; "
                   "РК: законы № 94-V, 191-IV, 11-VI; PCI DSS, PSD2) и проверяет покрытие требований.")
    criteria = [C.COMPLIANCE]
    llm_full_text = True
    llm_focus = ("Проверь соответствие ТЗ регуляторным требованиям. Используй фрагменты базы знаний "
                 "в <knowledge_base> как основной источник норм и ссылайся на них в поле reference. "
                 "Сообщай: (1) требования, прямо противоречащие нормам; (2) отсутствующие обязательные "
                 "требования для применимых норм. Не ссылайся на нормы, которых нет в базе знаний, "
                 "если не уверен в их существовании.")

    def __init__(self, retriever=None, jurisdiction: str = "auto"):
        super().__init__(retriever)
        self.matrix: list[dict] = []
        self.jurisdiction = jurisdiction
        self.detected: set[str] = set()

    def _scope(self, text: str) -> set[str]:
        if self.jurisdiction == "auto":
            return detect_jurisdiction(text)
        if self.jurisdiction == "all":
            return {"RU", "KZ", "INTL"}
        return {self.jurisdiction.upper(), "INTL"}

    def llm_context(self, doc):
        text = norm(doc.full_text)
        chunks = []
        scope = self._scope(text)
        for reg in kb.regulations():
            if reg.get("jurisdiction", "INTL") in scope and any(re.search(t, text) for t in reg["triggers"]):
                for c in reg["controls"]:
                    chunks.append(f"[{reg['short']}, {c['clause']}] {c['name']}: {c['text']}")
        return "\n".join(chunks)

    def analyze(self, doc):
        out = []
        text = norm(doc.full_text)
        self.matrix = []
        scope = self._scope(text)
        self.detected = scope
        for reg in kb.regulations():
            jur = reg.get("jurisdiction", "INTL")
            in_scope = jur in scope
            triggers = [t for t in reg["triggers"] if re.search(t, text)] if in_scope else []
            row = {"id": reg["id"], "short": reg["short"], "title": reg["title"], "jurisdiction": jur,
                   "applicable": bool(triggers),
                   "reason": "" if triggers else ("другая юрисдикция" if not in_scope else "нет признаков применимости"),
                   "controls": []}
            self.matrix.append(row)
            if not triggers:
                continue
            for c in reg["controls"]:
                ref = f"{reg['short']}, {c['clause']}"
                violations = self._forbidden(doc, c, ref)
                out.extend(violations)
                if "retention_min_years" in c:
                    status, fs = self._retention(doc, c, ref)
                    out.extend(fs)
                    if violations:
                        status = "violated"
                elif violations:
                    status = "violated"
                else:
                    status = "covered" if any(re.search(k, text) for k in c["keywords"]) else "missing"
                    if status == "missing":
                        out.append(self.finding(
                            C.COMPLIANCE, c["severity"],
                            f"Не отражено обязательное требование ({reg['short']}): {c['name']}.",
                            recommendation=c["recommendation"], reference=ref, basis=c["text"],
                            key=c["id"], confidence=0.75))
                row["controls"].append({"id": c["id"], "name": c["name"], "clause": c["clause"], "status": status})
        return out

    def _forbidden(self, doc, c, ref):
        """Прямые нарушения нормы в тексте требования (например, проверка ПОСЛЕ открытия счёта)."""
        fs = []
        for r in doc.requirements:
            t = norm(r.text)
            if any(re.search(p, t) for p in c.get("forbidden", [])):
                fs.append(self.finding(
                    C.COMPLIANCE, "critical" if c["severity"] == "high" else "high",
                    f"Требование противоречит норме: {c['name']}.",
                    r, recommendation=c["recommendation"], reference=ref, basis=c["text"],
                    key=c["id"], confidence=0.85))
        return fs

    def _retention(self, doc, c, ref):
        min_s = c["retention_min_years"] * 365 * 86400
        found = []
        for r in doc.requirements:
            t = norm(r.text)
            if not re.search(r"\bхран\w*", t) or not any(re.search(k, t) for k in c["keywords"] + [r"операц", r"сведени"]):
                continue
            for q in extract_quantities(t):
                if q["dim"] == "time" and q["value"] >= 86400:
                    found.append((r, q["value"]))
                    break
        fs = []
        if not found:
            fs.append(self.finding(
                C.COMPLIANCE, c["severity"], f"Не установлен срок хранения: {c['name']}.",
                recommendation=c["recommendation"], reference=ref, basis=c["text"], key=c["id"], confidence=0.75))
            return "missing", fs
        bad = [(r, v) for r, v in found if v < min_s]
        for r, v in bad:
            fs.append(self.finding(
                C.COMPLIANCE, c["severity"],
                f"Срок хранения {human_time(v)} меньше требуемого ({human_time(c['retention_min_years'] * 365 * 86400)}): {c['name']}.",
                r, recommendation=c["recommendation"], reference=ref, basis=c["text"], key=c["id"], confidence=0.85))
        return ("violated" if bad else "covered"), fs
