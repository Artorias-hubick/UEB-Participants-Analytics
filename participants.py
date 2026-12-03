"""Розбір таблиці «Аналітика учасників торгів УЕБ».

Кожен лист — одна декада: «Д<декада><місяць>», напр. Д1 = 1-ша декада січня, Д2л = 2-га лютого.
  ""=січень, л=лютий, Б=березень, К=квітень, Т=травень, Ч=червень, ЛИ=липень,
  С=серпень, В=вересень, Ж=жовтень, Лист=листопад, груд=грудень.
Колонка A: «N Назва», колонка B: назва (беремо B; якщо порожньо — A без номера).
Лист «Аркуш1», рядки 1–3: місяць / декада / прибуток декади (довідково).
"""
from __future__ import annotations

import re

from sheets import cell, num

SPREADSHEET_ID = "1br4PI-25bFu7dLwyMuCE8H3fLjlrQ88-r1DPLHt9o6Q"
YEAR = 2026
SUMMARY_SHEET = "Аркуш1"

MONTH_SUFFIX = {"": 1, "л": 2, "б": 3, "к": 4, "т": 5, "ч": 6, "ли": 7,
                "с": 8, "в": 9, "ж": 10, "лист": 11, "груд": 12}
MONTH_NAMES = {"СІЧЕНЬ": 1, "ЛЮТИЙ": 2, "БЕРЕЗЕНЬ": 3, "КВІТЕНЬ": 4, "ТРАВЕНЬ": 5, "ЧЕРВЕНЬ": 6, "ЛИПЕНЬ": 7,
               "СЕРПЕНЬ": 8, "ВЕРЕСЕНЬ": 9, "ЖОВТЕНЬ": 10, "ЛИСТОПАД": 11, "ГРУДЕНЬ": 12}
_SHEET_RE = re.compile(r"^Д\s*([123])\s*([^\d\s]*)$")


def decade_of_sheet(title: str) -> tuple[int, int] | None:
    """«Д2Лист» → (11, 2); не лист декади → None."""
    m = _SHEET_RE.match(title.strip())
    if not m:
        return None
    month = MONTH_SUFFIX.get(m[2].lower())
    return (month, int(m[1])) if month else None


def decade_key(year: int, month: int, decade: int) -> str:
    return f"{year}-{month:02d}-{decade}"


def norm_key(name: str) -> str:
    """Ключ для порівняння назв: регістр, крапки, лапки, тире і пробіли не важать."""
    s = name.upper().replace(".", "").replace("–", "-").replace("—", "-")
    s = re.sub(r"[«»“”„\"']", '"', s)
    return re.sub(r"\s+", " ", s).strip()


def clean_name(row: list) -> str:
    name = str(cell(row, 1)).strip() or re.sub(r"^\d+[\s.)]*", "", str(cell(row, 0)).strip())
    return re.sub(r"\s+", " ", name).strip()


def parse_decade_sheet(rows: list[list]) -> tuple[list[str], int]:
    """(унікальні назви у порядку листа, кількість дублікатів)."""
    names, seen, dups = [], set(), 0
    for row in rows:
        name = clean_name(row)
        if not name:
            continue
        k = norm_key(name)
        if k in seen:
            dups += 1
            continue
        seen.add(k)
        names.append(name)
    return names, dups


def parse_summary_profit(rows: list[list], year: int) -> dict[str, float]:
    """Рядок «прибуток декади» з Аркуш1: {"2026-01-1": 1435640.05, ...}."""
    if len(rows) < 3:
        return {}
    out, month = {}, None
    width = max(len(r) for r in rows[:3])
    for c in range(2, width):
        head = str(cell(rows[0], c)).upper()
        found = next((m for n, m in MONTH_NAMES.items() if n in head), None)
        month = found or month
        dec = re.match(r"\s*([123])", str(cell(rows[1], c)))
        value = num(cell(rows[2], c))
        if month and dec and value is not None:
            out[decade_key(year, month, int(dec[1]))] = value
    return out


def build_payload(sheets_rows: dict[str, list[list]], summary_rows: list[list], year: int = YEAR) -> dict:
    decades, warnings = [], []
    for title, rows in sheets_rows.items():
        md = decade_of_sheet(title)
        if not md:
            continue
        names, dups = parse_decade_sheet(rows)
        if dups:
            warnings.append(f"Лист «{title}»: {dups} повторних назв — враховано один раз")
        decades.append({"key": decade_key(year, *md), "sheet": title, "names": names})
    decades.sort(key=lambda d: d["key"])
    keys = [d["key"] for d in decades]
    if len(set(keys)) != len(keys):
        warnings.append("Є кілька листів для однієї декади — перевірте назви листів")
    sets = [frozenset(norm_key(n) for n in d["names"]) for d in decades]
    for i in range(len(decades)):
        for j in range(i + 1, len(decades)):
            if sets[i] and sets[i] == sets[j]:
                warnings.append(f"Листи «{decades[i]['sheet']}» і «{decades[j]['sheet']}» мають однаковий "
                                f"список учасників — можливо, скопійовано не той список")
    return {"year": year, "decades": decades, "sheetProfit": parse_summary_profit(summary_rows, year),
            "warnings": warnings}
