"""Accès commun aux données de kapsi-ops (CSV dans data/, configuration dans config/)."""
from __future__ import annotations

import csv
import datetime as dt
import json
import os
from pathlib import Path

ROOT = Path(os.environ.get("KAPSI_OPS_ROOT", Path(__file__).resolve().parent.parent))


def path(rel: str) -> Path:
    return ROOT / rel


def read(rel: str) -> list[dict]:
    p = path(rel)
    if not p.exists():
        return []
    with p.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def header(rel: str) -> list[str]:
    with path(rel).open(encoding="utf-8", newline="") as f:
        return next(csv.reader(f), [])


def append(rel: str, row: dict) -> None:
    cols = header(rel)
    with path(rel).open("a", encoding="utf-8", newline="") as f:
        csv.DictWriter(f, fieldnames=cols).writerow({c: row.get(c, "") for c in cols})


def config(name: str) -> dict:
    return json.loads(path(f"config/{name}.json").read_text(encoding="utf-8"))


def num(v) -> float:
    """Nombre tolérant : « 1 200,50 » ou « 1200.5 » ; vide → 0."""
    s = str(v or "").replace(" ", "").replace(" ", "").replace(",", ".")
    try:
        return float(s) if s else 0.0
    except ValueError:
        return 0.0


def date(v) -> dt.date | None:
    try:
        return dt.date.fromisoformat(str(v).strip())
    except ValueError:
        return None


def today(override: str | None = None) -> dt.date:
    return date(override) if override else dt.date.today()
