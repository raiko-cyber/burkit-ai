"""Агент тестируемости: измеримость требований и генерация критериев приёмки (Given/When/Then)."""
from __future__ import annotations

import re

from ..models import AcceptanceCriterion, Criterion as C
from ..textutil import HAS_DIGIT, norm
from .base import Agent

QUALITATIVE = (r"\bбыстр|\bудобн|\bинтуитивн|\bпонятн|\bвысок\w* (доступн|производ|надежн|скорост)|\bнадежн|"
               r"\bмасштабируем|\bэффективн|\bоптимальн|\bпроизводительн|\bстабильн|\bкорректн|"
               r"\bсвоевременн|\bоперативн|\bотказоустойчив")
NFR_WORDS = r"доступност|производительност|врем\w* (ответа|отклика)|нагрузк|пропускн"

AC_SCHEMA = {
    "type": "object",
    "properties": {"items": {"type": "array", "items": {
        "type": "object",
        "properties": {"req_id": {"type": "string"}, "given": {"type": "string"},
                       "when": {"type": "string"}, "then": {"type": "string"}},
        "required": ["req_id", "given", "when", "then"], "additionalProperties": False}}},
    "required": ["items"], "additionalProperties": False,
}


def rule_acceptance(req) -> AcceptanceCriterion:
    text = req.text.rstrip(".")
    given = "Пользователь авторизован, система в штатном режиме"
    m = re.match(r"^(если|при|в случае|после)\b(.+?),\s*(.+)$", text, re.I)
    if m:
        given = (m.group(1) + m.group(2)).strip()
        text = m.group(3)
    mm = re.search(r"\b(долж\w+|может|обязан\w*)\s+(.+)$", text, re.I)
    action = mm.group(2) if mm else text
    when = "выполняется сценарий, описанный в требовании " + req.id
    then = "Система " + action if mm else text
    return AcceptanceCriterion(req.id, given, when, then.strip())


class TestabilityAgent(Agent):
    name = "testability"
    title = "Агент тестируемости"
    description = "Ищет требования без измеримого критерия и формирует критерии приёмки Given/When/Then."
    criteria = [C.TESTABILITY]
    llm_focus = ("Найди требования, которые невозможно проверить тестом: нет измеримого критерия, "
                 "числового значения, единицы измерения, условий измерения (нагрузка, перцентиль, "
                 "период), однозначного ожидаемого результата.")

    def analyze(self, doc):
        out = []
        for r in doc.requirements:
            t = norm(r.text)
            if HAS_DIGIT.search(t):
                continue
            if re.search(QUALITATIVE, t) or re.search(NFR_WORDS, t):
                out.append(self.finding(
                    C.TESTABILITY, "high" if re.search(NFR_WORDS + r"|масштаб|надежн", t) else "medium",
                    "Требование не содержит измеримого критерия приёмки — его невозможно однозначно проверить тестом.",
                    r, recommendation="Добавьте метрику, целевое значение, единицу и условия измерения "
                                      "(например, «p95 ≤ 2 с при 300 TPS», «доступность ≥ 99,95% в месяц»).",
                    key="not-measurable", confidence=0.8))
        return out

    def acceptance(self, doc) -> list[AcceptanceCriterion]:
        return [rule_acceptance(r) for r in doc.requirements]

    def llm_acceptance(self, doc, llm) -> list[AcceptanceCriterion]:
        from .base import LLM_SYSTEM_BASE, render_document
        system = LLM_SYSTEM_BASE + ("\n\nТВОЯ РОЛЬ: тест-аналитик. Для каждого требования сформулируй "
                                    "один ключевой критерий приёмки в формате Given/When/Then с конкретными "
                                    "значениями. Если требование неизмеримо — предложи разумное измеримое значение "
                                    "и пометь его как «[предложено]».")
        data = llm.json(system, render_document(doc) + "\n\nВерни критерии приёмки в формате JSON.", AC_SCHEMA)
        ids = doc.ids
        return [AcceptanceCriterion(i["req_id"], i["given"], i["when"], i["then"], "llm")
                for i in data.get("items", []) if i["req_id"] in ids]
