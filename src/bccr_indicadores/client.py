"""Cliente async de la API de indicadores del BCCR (cualquier código, con límite de ritmo y reintentos)."""

from __future__ import annotations

import asyncio
import datetime as dt
import time
from dataclasses import dataclass

import httpx

BASE_URL = "https://apim.bccr.fi.cr/SDDE/api/Bccr.Ge.SDDE.Publico.Indicadores.API"


class BccrError(Exception):
    """Fallo de la API (red, formato o límite)."""


class BccrAuthError(BccrError):
    """Token ausente, inválido o vencido (HTTP 401/403)."""


class BccrNotFound(BccrError):
    """El código de indicador no existe (HTTP 404) o no devolvió datos."""


@dataclass(frozen=True)
class Point:
    fecha: dt.date
    valor: float


@dataclass(frozen=True)
class Series:
    codigo: str
    nombre: str
    puntos: list[Point]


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
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        return headers

    async def _pace(self) -> None:
        async with self._lock:  # separa las peticiones para no disparar el 429
            wait = self._last + self._min_interval - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            self._last = time.monotonic()

    async def series(self, codigo: str | int, desde: dt.date, hasta: dt.date) -> Series:
        params = {
            "fechaInicio": desde.strftime("%Y/%m/%d"),
            "fechaFin": hasta.strftime("%Y/%m/%d"),
            "idioma": "ES",
        }
        url = f"{BASE_URL}/indicadoresEconomicos/{codigo}/series"
        for attempt in range(self._max_retries + 1):
            await self._pace()
            try:
                resp = await self._http.get(url, params=params, headers=self._headers())
            except httpx.HTTPError as e:
                raise BccrError(f"red: {e}") from e
            if resp.status_code == 429 and attempt < self._max_retries:
                retry = resp.headers.get("Retry-After", "")
                await asyncio.sleep(float(retry) if retry.isdigit() else 2.0 * (attempt + 1))
                continue
            break
        if resp.status_code in (401, 403):
            raise BccrAuthError(f"token inválido o vencido (HTTP {resp.status_code})")
        if resp.status_code == 404:
            raise BccrNotFound(str(codigo))
        if resp.status_code != 200:
            raise BccrError(f"HTTP {resp.status_code}")
        try:
            dato = resp.json()["datos"][0]
            puntos = [
                Point(dt.date.fromisoformat(p["fecha"][:10]), float(p["valorDatoPorPeriodo"]))
                for p in dato["series"]
            ]
            return Series(str(dato["codigoIndicador"]), dato["nombreIndicador"], puntos)
        except (KeyError, IndexError, ValueError, TypeError) as e:
            raise BccrNotFound(f"{codigo}: respuesta sin datos ({e})") from e

    async def ultimo(self, codigo: str | int, dias: int = 7) -> tuple[Series, Point]:
        hoy = dt.date.today()
        s = await self.series(codigo, hoy - dt.timedelta(days=dias), hoy)
        if not s.puntos:
            raise BccrNotFound(f"{codigo}: sin datos en los últimos {dias} días")
        return s, s.puntos[-1]

    async def aclose(self) -> None:
        await self._http.aclose()
