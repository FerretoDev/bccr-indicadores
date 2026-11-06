"""Catálogo local de indicadores (código → nombre), que crece con scripts/discover.py.

La API del BCCR no tiene endpoint de catálogo, así que los códigos se descubren sondeando
y se guardan en data/catalog.json. Solo se anotan los que la API confirmó.
"""

from __future__ import annotations

import json
from pathlib import Path

CATALOG_PATH = Path(__file__).resolve().parents[2] / "data" / "catalog.json"


def load(path: Path = CATALOG_PATH) -> dict[str, str]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save(catalog: dict[str, str], path: Path = CATALOG_PATH) -> None:
    ordered = dict(sorted(catalog.items(), key=lambda kv: int(kv[0])))
    path.write_text(json.dumps(ordered, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def search(catalog: dict[str, str], text: str) -> dict[str, str]:
    needle = text.lower()
    return {c: n for c, n in catalog.items() if needle in n.lower()}
