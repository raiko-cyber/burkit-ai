"""Простой TF-IDF ретривер (без внешних зависимостей) для RAG-обоснования замечаний."""
from __future__ import annotations

import math
import re
from collections import Counter

from .textutil import norm

_STOP = set("и в во на по с со к ко о об от до из за для не или а но что как при это быть "
            "должна должен должны система системы требование".split())


def _tokens(text: str) -> list[str]:
    toks = re.findall(r"[a-zа-я0-9]+", norm(text))
    return [t[:6] for t in toks if t not in _STOP and len(t) > 1]  # грубый стемминг усечением


class Retriever:
    def __init__(self, passages: list[dict]):
        self.passages = passages
        docs = [Counter(_tokens(p["title"] + " " + p["text"])) for p in passages]
        n = len(docs)
        df = Counter()
        for d in docs:
            df.update(d.keys())
        self.idf = {t: math.log((n + 1) / (c + 0.5)) for t, c in df.items()}
        self.vecs = [self._vec(d) for d in docs]

    def _vec(self, counts: Counter) -> dict[str, float]:
        v = {t: (1 + math.log(c)) * self.idf.get(t, 0.0) for t, c in counts.items()}
        n = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / n for t, x in v.items()}

    def search(self, query: str, k: int = 3) -> list[tuple[float, dict]]:
        q = self._vec(Counter(_tokens(query)))
        scored = []
        for vec, p in zip(self.vecs, self.passages):
            s = sum(w * vec.get(t, 0.0) for t, w in q.items())
            if s > 0:
                scored.append((s, p))
        scored.sort(key=lambda x: -x[0])
        return scored[:k]
