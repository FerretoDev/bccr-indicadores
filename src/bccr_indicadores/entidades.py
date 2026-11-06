"""Tipo de cambio de ventanilla por entidad (cuadro 1015 del BCCR)."""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass

from bccr_indicadores.client import BccrClient, Series

CUADRO_ENTIDADES = 1015
_RUIDO = re.compile(r"\b(tipo de cambio|tc|compra|venta|diferencial cambiario|dc)\b|[.,]", re.IGNORECASE)


@dataclass
class Entidad:
    nombre: str
    compra: float | None = None
    venta: float | None = None
    fecha: dt.date | None = None

    @property
    def diferencial(self) -> float | None:
        return None if self.compra is None or self.venta is None else round(self.venta - self.compra, 2)


def _clave(nombre: str) -> str:
    return re.sub(r"\s+", " ", _RUIDO.sub(" ", nombre)).strip().lower()


def agrupar(series: list[Series]) -> list[Entidad]:
    """Une compra y venta de cada entidad con el último dato de cada serie. Ignora los diferenciales."""
    por_clave: dict[str, Entidad] = {}
    for s in series:
        low = s.nombre.lower()
        if not s.puntos or "diferencial" in low or re.match(r"^dc\b", low):
            continue
        lado = "compra" if "compra" in low else "venta" if "venta" in low else None
        if lado is None:
            continue
        ent = por_clave.setdefault(_clave(s.nombre), Entidad(nombre=_clave(s.nombre).title()))
        ultimo = s.puntos[-1]
        setattr(ent, lado, ultimo.valor)
        ent.fecha = max(ent.fecha, ultimo.fecha) if ent.fecha else ultimo.fecha
    return sorted(por_clave.values(), key=lambda e: e.nombre)


async def vigentes(client: BccrClient, hoy: dt.date | None = None) -> list[Entidad]:
    hoy = hoy or dt.date.today()
    _, series = await client.cuadro_series(CUADRO_ENTIDADES, hoy - dt.timedelta(days=5), hoy)
    return agrupar(series)
