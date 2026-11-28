"""Агент-критик: дедупликация, калибровка важности, отсев ложных срабатываний (LLM-судья)."""
from __future__ import annotations

import re

from .. import kb
from ..models import DOC, SEVERITIES, SEVERITY_ORDER, Criterion as C, Document, Finding
from ..rag import Retriever
from ..textutil import norm, short
from .base import LLM_SYSTEM_BASE

# Группы близких критериев: замечание LLM к требованию, у которого уже есть замечание
# из той же группы, считается тем же дефектом и присоединяется к нему.
FAMILIES = [
    {C.SECURITY, C.COMPLIANCE, C.NFR},
    {C.COMPLETENESS, C.TESTABILITY},
]
# Нормализация критерия по содержанию замечания (LLM иногда выбирает соседний критерий).
CRITERION_BY_TEXT = [
    (r"противореч|расхожден|конфликт\w* (значен|требован)|несогласован\w* (значен|параметр)", C.CONSISTENCY),
    (r"несуществующ\w* (требован|пункт|ссылк)|ссылк\w*[^.]{0,30}несуществ|висяч\w* ссылк|дублир\w* идентификатор", C.TRACEABILITY),
]
CATALOG_THRESHOLD = 0.3


def build_catalog() -> list[dict]:
    """Каталог документных проверок системы: ключ + название (для сопоставления замечаний LLM)."""
    from .security import REQUIRED
    out = []
    cl = kb.checklists()
    for d in cl["domains"]:
        out += [{"ref": i["id"], "title": i["name"], "text": d["title"]} for i in d["items"]]
    out += [{"ref": s["id"], "title": s["name"], "text": "раздел ТЗ"} for s in cl["gost_sections"]]
    for reg in kb.regulations():
        out += [{"ref": c["id"], "title": c["name"], "text": c["recommendation"]} for c in reg["controls"]]
    out += [{"ref": k, "title": name, "text": crit} for k, name, _, _, crit in REQUIRED]
    return out

MONEY = r"сумм|лимит|перевод|платеж|списан|карт|\bcvv|парол|ключ|комисси"

VERDICT_SCHEMA = {
    "type": "object",
    "properties": {"verdicts": {"type": "array", "items": {
        "type": "object",
        "properties": {"index": {"type": "integer"}, "keep": {"type": "boolean"},
                       "severity": {"type": "string", "enum": SEVERITIES}, "comment": {"type": "string"}},
        "required": ["index", "keep", "severity", "comment"], "additionalProperties": False}}},
    "required": ["verdicts"], "additionalProperties": False,
}


class CriticAgent:
    name = "critic"
    title = "Агент-критик (судья)"

    def __init__(self, min_confidence: float = 0.5):
        self.min_confidence = min_confidence
        self.catalog = Retriever(build_catalog())

    def canonicalize(self, findings: list[Finding]) -> None:
        """Приводит замечания LLM к словарю системы: критерий по смыслу, код проверки для DOC."""
        for f in findings:
            if f.source != "llm":
                continue
            text = norm(f.message)
            for pat, crit in CRITERION_BY_TEXT:
                if re.search(pat, text):
                    f.criterion = crit
                    break
            if f.req_id == DOC and not f.key:
                hits = self.catalog.search(f.message + " " + f.recommendation, k=1)
                if hits and hits[0][0] >= CATALOG_THRESHOLD:
                    f.key = hits[0][1]["ref"]

    def review(self, doc: Document, findings: list[Finding], llm=None) -> tuple[list[Finding], list[Finding]]:
        rejected: list[Finding] = []
        kept: list[Finding] = []
        for f in findings:
            if f.confidence < self.min_confidence:
                f.critic_note = "Отклонено: низкая уверенность"
                rejected.append(f)
            else:
                kept.append(f)
        self.canonicalize(kept)
        merged = self._merge(kept)
        for f in merged:
            req = doc.req(f.req_id)
            if req is not None and f.severity == "medium" and re.search(MONEY, norm(req.text)) \
                    and f.criterion in ("Непротиворечивость", "Однозначность", "Полнота"):
                f.severity = "high"
                f.critic_note = (f.critic_note + " " if f.critic_note else "") + \
                    "Важность повышена: требование затрагивает денежные операции/чувствительные данные."
        if llm is not None and merged:
            merged, rej = self._llm_verify(doc, merged, llm)
            rejected.extend(rej)
        merged.sort(key=lambda f: (-SEVERITY_ORDER[f.severity], f.req_id == DOC, f.req_id, f.criterion))
        return merged, rejected

    @staticmethod
    def _merge(findings: list[Finding]) -> list[Finding]:
        """Сливает замечания к одному требованию по одному критерию (от разных агентов/правил)."""
        groups: dict[tuple, Finding] = {}
        order = []
        # сначала замечания правил, затем LLM — чтобы LLM присоединялись к уже найденным
        for f in sorted(findings, key=lambda x: x.source == "llm"):
            if f.req_id == DOC:
                k = (DOC, f.key) if f.key else (DOC, f.criterion, f.message)
            else:
                k = (f.req_id, f.criterion)
                if f.source == "llm" and k not in groups:
                    fam = next((s for s in FAMILIES if f.criterion in s), set())
                    same = next((g for g in order if g[0] == f.req_id and len(g) == 2 and g[1] in fam), None)
                    if same is not None:
                        k = same
            if k not in groups:
                groups[k] = f
                order.append(k)
                continue
            g = groups[k]
            if f.message not in g.message:
                g.message += " " + f.message
            if f.recommendation and f.recommendation not in g.recommendation:
                g.recommendation += " " + f.recommendation
            if f.reference and f.reference not in g.reference:
                g.reference = "; ".join(x for x in (g.reference, f.reference) if x)
            if f.basis and not g.basis:
                g.basis = f.basis
            if SEVERITY_ORDER[f.severity] > SEVERITY_ORDER[g.severity]:
                g.severity = f.severity
            if f.agent not in g.agent.split("+"):
                g.agent += "+" + f.agent
            if f.source != g.source:
                g.source = "rules+llm"
            g.confidence = max(g.confidence, f.confidence)
        return [groups[k] for k in order]

    def _llm_verify(self, doc, findings, llm):
        system = LLM_SYSTEM_BASE + (
            "\n\nТВОЯ РОЛЬ: агент-критик. Тебе дан список замечаний других агентов к ТЗ. Для каждого "
            "замечания реши, является ли оно реальным дефектом документа (keep=true) или ложным "
            "срабатыванием (keep=false), и откалибруй важность: critical — прямое нарушение закона/"
            "стандарта или угроза денежным средствам; high — существенный риск ошибки реализации; "
            "medium — требует уточнения; low — стилистика. В comment кратко обоснуй решение.")
        lines = []
        for i, f in enumerate(findings):
            req = doc.req(f.req_id)
            ctx = short(req.text, 300) if req else "(весь документ)"
            lines.append(f"[{i}] {f.req_id} | {f.criterion} | {f.severity} | {f.message} | Текст: {ctx}")
        user = ("<document_outline>\n" + "\n".join(doc.sections) + "\n</document_outline>\n"
                "<findings>\n" + "\n".join(lines) + "\n</findings>\n\nВерни вердикт по каждому замечанию в формате JSON.")
        data = llm.json(system, user, VERDICT_SCHEMA)
        verdicts = {v["index"]: v for v in data.get("verdicts", [])}
        kept, rejected = [], []
        for i, f in enumerate(findings):
            v = verdicts.get(i)
            if v is None:
                kept.append(f)
                continue
            note = "LLM-критик: " + v["comment"]
            f.critic_note = (f.critic_note + " " if f.critic_note else "") + note
            if v["keep"]:
                f.severity = v["severity"]
                kept.append(f)
            else:
                rejected.append(f)
        return kept, rejected
