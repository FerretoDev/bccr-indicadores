"""API REST: expone cualquier indicador del BCCR con caché corta."""

from __future__ import annotations

import datetime as dt
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from pydantic_settings import BaseSettings, SettingsConfigDict

from bccr_indicadores import catalog
from bccr_indicadores.client import BccrAuthError, BccrClient, BccrError, BccrNotFound

CACHE_TTL = 900.0


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    bccr_token: str = ""


def create_app(client: BccrClient | None = None) -> FastAPI:
    cache: dict[tuple, tuple[float, dict]] = {}

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.client = client or BccrClient(Settings().bccr_token)
        yield
        await app.state.client.aclose()

    app = FastAPI(title="BCCR Indicadores", lifespan=lifespan)

    @app.get("/catalogo")
    async def get_catalogo(q: str | None = None) -> dict[str, str]:
        data = catalog.load()
        return catalog.search(data, q) if q else data

    @app.get("/indicadores/{codigo}")
    async def get_series(
        codigo: str,
        desde: dt.date | None = None,
        hasta: dt.date | None = None,
        ultimo: bool = Query(False, description="solo el dato más reciente"),
    ) -> dict:
        hasta = hasta or dt.date.today()
        desde = desde or hasta - dt.timedelta(days=7)
        key = (codigo, desde, hasta, ultimo)
        hit = cache.get(key)
        if hit and time.monotonic() - hit[0] < CACHE_TTL:
            return hit[1]
        try:
            s = await app.state.client.series(codigo, desde, hasta)
        except BccrNotFound as e:
            raise HTTPException(404, f"indicador no encontrado o sin datos: {e}") from e
        except BccrAuthError as e:
            raise HTTPException(502, f"BCCR rechazó el token: {e}") from e
        except BccrError as e:
            raise HTTPException(502, str(e)) from e
        puntos = [{"fecha": p.fecha.isoformat(), "valor": p.valor} for p in s.puntos]
        out = {"codigo": s.codigo, "nombre": s.nombre, "puntos": puntos[-1:] if ultimo else puntos}
        cache[key] = (time.monotonic(), out)
        return out

    return app


app = create_app()
