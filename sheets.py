"""Читання Google Таблиць сервісним акаунтом KT_bot і розбір значень у форматі uk-UA.

Таблиця має бути відкрита для сервісного акаунта (Поділитися → «Читач»):
    sheets-bot-reader@kegen-trade.iam.gserviceaccount.com
Шлях до ключа: змінна середовища GOOGLE_SERVICE_ACCOUNT_FILE, або service-account.json
у цій папці, або в батьківській (KT_bot).
"""
from __future__ import annotations

import datetime as dt
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
SA_CANDIDATES = (
    os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE", ""),
    os.path.join(HERE, "service-account.json"),
    os.path.join(os.path.dirname(HERE), "service-account.json"),
)


def service():
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    for path in SA_CANDIDATES:
        if path and os.path.exists(path):
            creds = service_account.Credentials.from_service_account_file(path, scopes=SCOPES)
            return build("sheets", "v4", credentials=creds, cache_discovery=False)
    raise FileNotFoundError("Не знайдено service-account.json (див. README)")


def quote(sheet: str) -> str:
    return "'" + sheet.replace("'", "''") + "'"


def sheet_titles(svc, spreadsheet_id: str) -> list[str]:
    meta = svc.spreadsheets().get(spreadsheetId=spreadsheet_id, fields="sheets.properties.title").execute()
    return [s["properties"]["title"] for s in meta["sheets"]]


def read_ranges(svc, spreadsheet_id: str, ranges: list[str]) -> list[list[list[str]]]:
    """Значення так, як їх видно в таблиці (FORMATTED_VALUE): "6 515,87", "01.12.2026"."""
    res = svc.spreadsheets().values().batchGet(spreadsheetId=spreadsheet_id, ranges=ranges).execute()
    return [vr.get("values", []) for vr in res["valueRanges"]]


_SPACES = re.compile(r"[\s  ]")


def num(v) -> float | None:
    """"1 435 640,05" → 1435640.05; порожнє, "-" або текст → None."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    if not isinstance(v, str):
        return None
    s = _SPACES.sub("", v).replace(",", ".").rstrip("%")
    try:
        return float(s)
    except ValueError:
        return None


def date(v) -> dt.date | None:
    """"01.12.2026" → date; інші формати → None."""
    if not isinstance(v, str):
        return None
    m = re.fullmatch(r"\s*(\d{1,2})\.(\d{1,2})\.(\d{4})\s*", v)
    if not m:
        return None
    try:
        return dt.date(int(m[3]), int(m[2]), int(m[1]))
    except ValueError:
        return None


def cell(row: list, i: int):
    return row[i] if i < len(row) else ""
