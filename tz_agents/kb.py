"""База знаний: нормативные акты, стандарты, доменные чек-листы."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

KB_DIR = Path(__file__).parent / "knowledge"


@lru_cache(maxsize=None)
def load(name: str):
    return json.loads((KB_DIR / f"{name}.json").read_text(encoding="utf-8"))


def regulations() -> list[dict]:
    return load("regulations")


def standards() -> list[dict]:
    return load("standards")


def checklists() -> dict:
    return load("checklists")


def passages() -> list[dict]:
    """Корпус фрагментов для RAG: стандарты + описания контролей НПА."""
    out = [dict(p) for p in standards()]
    for reg in regulations():
        for c in reg["controls"]:
            out.append({"ref": f'{reg["short"]}, {c["clause"]}', "title": c["name"], "text": c["text"]})
    return out
