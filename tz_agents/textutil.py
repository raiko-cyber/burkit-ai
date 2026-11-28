"""Утилиты обработки русского текста: нормализация, поиск, извлечение величин."""
from __future__ import annotations

import re

NBSP = "\xa0"


def norm(s: str) -> str:
    return s.lower().replace("ё", "е").replace(NBSP, " ")


def has(pattern: str, text: str) -> bool:
    return re.search(pattern, norm(text)) is not None


def words(text: str) -> list[str]:
    return re.findall(r"[\wа-яё]+", norm(text))


HAS_DIGIT = re.compile(r"\d")

_NUM = r"(\d{1,3}(?: \d{3})+|\d+(?:[.,]\d+)?)"
_MULT = r"(млрд|млн|тыс\.?)?"
_UNIT = (r"(₽|руб\w*|₸|тенге|тг\b|%|мс\b|миллисекунд\w*|сек\w*|с\b|минут\w*|мин\b|час\w*|"
         r"сут\w*|дн\w*|дней|месяц\w*|лет\b|год\w*|tps\b|rps\b)?")
QTY_RE = re.compile(_NUM + r"\s*" + _MULT + r"\s*" + _UNIT, re.I)

_MULT_VAL = {"млрд": 1e9, "млн": 1e6, "тыс": 1e3, "тыс.": 1e3}
DAY = 86400.0


def _unit(u: str) -> tuple[str | None, float]:
    if not u:
        return None, 1.0
    u = u.lower()
    if u == "₽" or u.startswith("руб"):
        return "rub", 1.0
    if u in ("₸", "тенге", "тг"):
        return "kzt", 1.0
    if u == "%":
        return "percent", 1.0
    if u.startswith("мс") or u.startswith("миллисек"):
        return "time", 0.001
    if u.startswith("сек") or u == "с":
        return "time", 1.0
    if u.startswith("мин"):
        return "time", 60.0
    if u.startswith("час"):
        return "time", 3600.0
    if u.startswith("сут") or u.startswith("дн") or u == "дней":
        return "time", DAY
    if u.startswith("месяц"):
        return "time", 30 * DAY
    if u.startswith("лет") or u.startswith("год"):
        return "time", 365 * DAY
    if u in ("tps", "rps"):
        return "rate", 1.0
    return None, 1.0


def extract_quantities(text: str) -> list[dict]:
    """Возвращает список величин: {value, dim, raw}. value нормализован
    (рубли, секунды, проценты)."""
    out = []
    for m in QTY_RE.finditer(norm(text)):
        num, mult, unit = m.group(1), m.group(2), m.group(3)
        try:
            v = float(num.replace(" ", "").replace(",", "."))
        except ValueError:
            continue
        if mult:
            v *= _MULT_VAL.get(mult, 1.0)
        dim, k = _unit(unit or "")
        if dim is None and mult:
            dim = "rub"  # «1 млн» без единицы в финтех-ТЗ — почти всегда сумма
        out.append({"value": v * k, "dim": dim, "raw": m.group(0).strip()})
    return out


def _years(v: float) -> str:
    n = int(v)
    if v != n:
        return "года"
    if n % 10 == 1 and n % 100 != 11:
        return "год"
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return "года"
    return "лет"


def human_time(seconds: float) -> str:
    if seconds >= 365 * DAY:
        v = seconds / (365 * DAY)
        return f"{v:g} {_years(v)}"
    for unit, k in (("дн.", DAY), ("ч", 3600), ("мин", 60), ("с", 1)):
        if seconds >= k:
            return f"{seconds / k:g} {unit}"
    return f"{seconds * 1000:g} мс"


def short(text: str, n: int = 160) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1] + "…"
