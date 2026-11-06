"""Cliente async de la API SDDE del BCCR (Estándar electrónico SDDE 2025).

Cubre indicadores (series, metadata) y cuadros (series de todos sus indicadores en una petición).
Espacia las peticiones y reintenta ante 429.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import time
from dataclasses import dataclass

import httpx

BASE_URL = "https://apim.bccr.fi.cr/SDDE/api/Bccr.GE.SDDE.Publico.Indicadores.API"


class BccrError(Exception):
    """Fallo de la API (red, formato o límite)."""


class BccrAuthError(BccrError):
    """Token ausente, inválido o vencido (401) o sin suscripción (403)."""


class BccrNotFound(BccrError):
    """El código no existe (404) o la respuesta no trae datos."""


@dataclass(frozen=True)
class Point:
    fecha: dt.date
    valor: float


@dataclass(frozen=True)
class Series:
    codigo: str
    nombre: str
    puntos: list[Point]


def _serie(dato: dict) -> Series:
    puntos = [
        Point(dt.date.fromisoformat(p["fecha"][:10]), float(p["valorDatoPorPeriodo"]))
        for p in dato["series"]
        if p.get("valorDatoPorPeriodo") is not None
    ]
    return Series(str(dato["codigoIndicador"]), dato["nombreIndicador"], puntos)


def _rango(desde: dt.date, hasta: dt.date) -> dict[str, str]:
    return {
        "fechaInicio": desde.strftime("%Y/%m/%d"),
        "fechaFin": hasta.strftime("%Y/%m/%d"),
        "idioma": "ES",
    }


class BccrClient:
    def __init__(
        self,
        token: str | None,
        http: httpx.AsyncClient | None = None,
        min_interval: float = 0.5,
        max_retries: int = 3,
    ):
        self._token = (token or "").strip() or None
        self._http = http or httpx.AsyncClient(timeout=20.0)
        self._min_interval = min_interval
        self._max_retries = max_retries
        self._lock = asyncio.Lock()
        self._last = 0.0

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self._token:  # sin token no se manda "Bearer " vacío
            headers["Authorization"] = f"Bearer {self._token}"
        return headers

    async def _pace(self) -> None:
        async with self._lock:
            wait = self._last + self._min_interval - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            self._last = time.monotonic()

    async def _get(self, path: str, params: dict[str, str]) -> dict:
        for attempt in range(self._max_retries + 1):
            await self._pace()
            try:
                resp = await self._http.get(f"{BASE_URL}/{path}", params=params, headers=self._headers())
            except httpx.HTTPError as e:
                raise BccrError(f"red: {e}") from e
            if resp.status_code == 429 and attempt < self._max_retries:
                retry = resp.headers.get("Retry-After", "")
                await asyncio.sleep(float(retry) if retry.isdigit() else 2.0 * (attempt + 1))
                continue
            break
        if resp.status_code in (401, 403):
            raise BccrAuthError(f"token inválido, vencido o sin suscripción (HTTP {resp.status_code})")
        if resp.status_code == 404:
            raise BccrNotFound(path)
        if resp.status_code != 200:
            raise BccrError(f"HTTP {resp.status_code}")
        try:
            return resp.json()
        except ValueError as e:
            raise BccrError(f"la respuesta no es JSON: {e}") from e

    async def series(self, codigo: str | int, desde: dt.date, hasta: dt.date) -> Series:
        body = await self._get(f"indicadoresEconomicos/{codigo}/series", _rango(desde, hasta))
        try:
            return _serie(body["datos"][0])
        except (KeyError, IndexError, ValueError, TypeError) as e:
            raise BccrNotFound(f"{codigo}: respuesta sin datos ({e})") from e

    async def cuadro_series(
        self, cuadro: str | int, desde: dt.date, hasta: dt.date
    ) -> tuple[str, list[Series]]:
        """Todas las series de un cuadro en una sola petición: (título, series)."""
        body = await self._get(f"cuadro/{cuadro}/series", _rango(desde, hasta))
        try:
            dato = body["datos"][0]
            return dato["titulo"], [_serie(i) for i in dato["indicadores"]]
        except (KeyError, IndexError, ValueError, TypeError) as e:
            raise BccrNotFound(f"cuadro {cuadro}: respuesta sin datos ({e})") from e

    async def metadata(self, codigo: str | int) -> dict:
        body = await self._get(f"indicadoresEconomicos/{codigo}/metadata", {"idioma": "ES"})
        try:
            return body["datos"][0]
        except (KeyError, IndexError) as e:
            raise BccrNotFound(f"{codigo}: sin metadata") from e

    async def aclose(self) -> None:
        await self._http.aclose()
