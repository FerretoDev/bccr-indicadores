"""Catálogo local de indicadores y cuadros (generado por scripts/build_catalog.py desde los Excel del BCCR)."""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data"


@cache
def indicadores() -> dict[str, dict]:
    return _load("indicadores.json")


@cache
def cuadros() -> dict[str, dict]:
    return _load("cuadros.json")


def _load(name: str) -> dict:
    path = DATA / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def search(items: dict[str, dict], text: str, fields: tuple[str, ...], limit: int = 100) -> dict[str, dict]:
    needle = text.lower()
    out = {}
    for code, item in items.items():
        if needle in " ".join(str(item.get(f, "")) for f in fields).lower():
            out[code] = item
            if len(out) >= limit:
                break
    return out
