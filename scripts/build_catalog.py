"""Convierte los Excel oficiales del BCCR (data/raw/) al catálogo JSON que usa la API.

Descarga previa (2 peticiones):
  GET {BASE}/indicadoresEconomicos/descargar?idioma=ES  y  GET {BASE}/cuadro/descargar?idioma=ES
  (Estándar API SDDE, anexo A) guardados como data/raw/indicadoresEconomicos.xlsx y data/raw/cuadro.xlsx
"""

import json
from pathlib import Path

import openpyxl

DATA = Path(__file__).resolve().parents[1] / "data"


def rows(name: str):
    ws = openpyxl.load_workbook(DATA / "raw" / f"{name}.xlsx", read_only=True).active
    it = ws.iter_rows(values_only=True)
    next(it)  # título
    next(it)  # encabezados
    return [r for r in it if r and r[0] is not None]


def clean(v):
    return str(v).strip() if v is not None else ""


indicadores: dict[str, dict] = {}
for r in rows("indicadoresEconomicos"):  # un mismo código puede aparecer en varios cuadros
    item = indicadores.setdefault(
        clean(r[0]),
        {"nombre": clean(r[1]), "descripcion": clean(r[2]), "periodicidad": clean(r[4]), "cuadros": []},
    )
    item["cuadros"].append(clean(r[5]))
cuadros = {
    clean(r[0]): {
        "titulo": clean(r[1]),
        "subtitulo": clean(r[2]),
        "periodicidad": clean(r[3]),
        "contenedor": clean(r[5]),
        "enlace": clean(r[6]),
    }
    for r in rows("cuadro")
}
(DATA / "indicadores.json").write_text(
    json.dumps(indicadores, ensure_ascii=False, indent=0) + "\n", encoding="utf-8"
)
(DATA / "cuadros.json").write_text(json.dumps(cuadros, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
print(len(indicadores), "indicadores;", len(cuadros), "cuadros")
