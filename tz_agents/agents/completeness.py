"""Агент полноты: доменные чек-листы финтеха и структура ТЗ по ГОСТ 34.602-2020."""
from __future__ import annotations

import re

from .. import kb
from ..models import Criterion as C
from ..textutil import norm
from .base import Agent


class CompletenessAgent(Agent):
    name = "completeness"
    title = "Агент полноты"
    description = "Обязательные сценарии предметной области (платежи, KYC, кредиты, карты, API) и разделы ГОСТ 34.602."
    criteria = [C.COMPLETENESS]
    llm_full_text = True
    llm_focus = ("Проверь полноту ТЗ: какие бизнес-сценарии, альтернативные и ошибочные потоки, роли, "
                 "состояния и интеграции не описаны, хотя они необходимы для данной финтех-функции. "
                 "Отдельно проверь, описаны ли негативные сценарии для каждой операции с деньгами. "
                 "Каждое отсутствующее звено — отдельный дефект с req_id=\"DOC\" или ID требования, "
                 "которое неполно.")

    def __init__(self, retriever=None):
        super().__init__(retriever)
        self.detected_domains: list[str] = []

    def llm_context(self, doc):
        lines = []
        for d in kb.checklists()["domains"]:
            lines.append(f"Чек-лист «{d['title']}»: " + "; ".join(i["name"] for i in d["items"]))
        return "\n".join(lines)

    def analyze(self, doc):
        out = []
        text = norm(doc.full_text)
        sections = norm(" | ".join(doc.sections))
        cl = kb.checklists()
        self.detected_domains = []
        for d in cl["domains"]:
            # домен применяется, только если его признаки встречаются достаточно часто:
            # одно упоминание «график платежей» не делает кредитное ТЗ платёжным
            hits = len(re.findall(d["triggers"], text))
            if hits < d.get("min_hits", 2):
                continue
            self.detected_domains.append(d["title"])
            for item in d["items"]:
                if not re.search(item["pattern"], text):
                    out.append(self.finding(
                        C.COMPLETENESS, item["severity"],
                        f"Не описан обязательный для домена «{d['title']}» аспект: {item['name']}.",
                        recommendation=f"Добавьте требования: {item['name'].lower()} — основной и ошибочные сценарии.",
                        key=item["id"], reference=f"Доменный чек-лист «{d['title']}»", confidence=0.8))
        for s in cl["gost_sections"]:
            if not re.search(s["pattern"], sections):
                out.append(self.finding(
                    C.COMPLETENESS, s["severity"],
                    f"Отсутствует раздел ТЗ «{s['name']}».",
                    recommendation=f"Добавьте раздел «{s['name']}» согласно ГОСТ 34.602-2020.",
                    key=s["id"], reference="ГОСТ 34.602-2020, раздел 5", confidence=0.85))
        return out
