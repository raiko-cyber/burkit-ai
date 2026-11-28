"""Агент трассируемости: идентификаторы, дубликаты, ссылки, незакрытые TBD, связь с целями."""
from __future__ import annotations

import re

from ..models import Criterion as C
from ..parser import ID_PATTERN
from ..textutil import norm
from .base import Agent

TBD = r"\btbd\b|\btbc\b|уточн\w* (позже|дополнительно|на этапе)|\?\?\?|\bxxx\b|определ\w* позже|будет определ|в разработке"


class TraceabilityAgent(Agent):
    name = "traceability"
    title = "Агент трассируемости"
    description = "Уникальность ID, висячие ссылки, незакрытые TBD, наличие целей для трассировки."
    criteria = [C.TRACEABILITY, C.COMPLETENESS]
    llm_focus = ("Проверь трассируемость: ссылки на несуществующие требования/документы/разделы, "
                 "требования без связи с бизнес-целями, незакрытые TBD/уточнения, дубликаты.")

    def analyze(self, doc):
        out = []
        ids = doc.ids
        base_ids = {r.id.split("#")[0] for r in doc.requirements}
        for r in doc.requirements:
            t = norm(r.text)
            if not r.has_explicit_id:
                out.append(self.finding(
                    C.TRACEABILITY, "low", "Требование не имеет уникального идентификатора — на него нельзя сослаться из тестов и задач.",
                    r, recommendation="Присвойте ID по принятой схеме (FR-/NFR-/SEC-).", key="no-id", confidence=0.9))
            if r.duplicate_of:
                out.append(self.finding(
                    C.TRACEABILITY, "medium", f"Дублирующийся идентификатор {r.duplicate_of}: два разных требования с одним ID.",
                    r, recommendation="Присвойте уникальный ID.", key="dup-id", confidence=0.95))
            own = r.id.split("#")[0]
            for ref in re.findall(r"\b(" + ID_PATTERN + r")\b", r.text, flags=re.I):
                ref = ref.upper()
                if ref != own and ref not in base_ids and ref not in ids:
                    out.append(self.finding(
                        C.TRACEABILITY, "medium", f"Ссылка на несуществующее требование {ref}.",
                        r, recommendation=f"Добавьте требование {ref} или исправьте ссылку.", key="dangling-ref", confidence=0.9))
            if re.search(TBD, t):
                out.append(self.finding(
                    C.COMPLETENESS, "high", "Незакрытая неопределённость (TBD/уточнить позже) — требование не может быть реализовано.",
                    r, recommendation="Определите значения до согласования ТЗ или вынесите в реестр открытых вопросов с владельцем и сроком.",
                    key="tbd", confidence=0.9))
        if not any(re.search(r"\bцел", norm(s)) for s in doc.sections):
            out.append(self.finding(
                C.TRACEABILITY, "medium", "В документе нет раздела с бизнес-целями — требования невозможно трассировать к целям.",
                recommendation="Добавьте раздел «Назначение и цели» с измеримыми целями и свяжите требования с ними.",
                key="no-goals", confidence=0.8))
        return out
