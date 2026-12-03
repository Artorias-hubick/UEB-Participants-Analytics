"""Збирає списки учасників торгів УЕБ по декадах → docs/participants-data.js і пушить на GitHub Pages.

Цей файл підключає сайт «UEB Analytics Hub» (репозиторій UEB-Auctions-Analytics), вкладки
«Учасники» і «Рейтинг учасників».

  python build.py            # прочитати таблицю, записати docs/participants-data.js, git push
  python build.py --no-push  # лише локально
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import os
import subprocess
import sys

import participants
import sheets

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_JS = os.path.join(HERE, "docs", "participants-data.js")
log = logging.getLogger("build")


def collect() -> dict:
    svc = sheets.service()
    titles = [t for t in sheets.sheet_titles(svc, participants.SPREADSHEET_ID) if participants.decade_of_sheet(t)]
    ranges = [f"{sheets.quote(t)}!A1:B" for t in titles] + [f"{sheets.quote(participants.SUMMARY_SHEET)}!A1:AL3"]
    blocks = sheets.read_ranges(svc, participants.SPREADSHEET_ID, ranges)
    payload = participants.build_payload(dict(zip(titles, blocks[:-1])), blocks[-1])
    if not payload["decades"]:
        raise RuntimeError("Не знайдено жодного листа декади (Д1, Д2л, …)")
    return {"updated": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), **payload}


def write_js(path: str, payload: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("window.UEB_PARTICIPANTS=")
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")


def git_push(message: str) -> None:
    def run(*a):
        return subprocess.run(["git", *a], cwd=HERE, capture_output=True, text=True, encoding="utf-8")

    run("add", "docs")
    if run("diff", "--cached", "--quiet").returncode == 0:
        log.info("Дані не змінились — пуш не потрібен")
        return
    for args in (("commit", "-m", message), ("push",)):
        res = run(*args)
        if res.returncode != 0:
            raise RuntimeError(f"git {args[0]}: {res.stderr or res.stdout}")
    log.info("Дані запушено на GitHub")


def main(argv: list[str]) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    data = collect()
    write_js(DATA_JS, data)
    log.info("docs/participants-data.js: %d декад", len(data["decades"]))
    for w in data["warnings"]:
        log.warning(w)
    if "--no-push" not in argv:
        git_push(f"data: participants update {dt.date.today():%Y-%m-%d}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
