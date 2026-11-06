"""API REST: cualquier indicador o cuadro del BCCR, el catálogo y el tipo de cambio por entidad."""

from __future__ import annotations

import datetime as dt
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from pydantic_settings import BaseSettings, SettingsConfigDict

from bccr_indicadores import catalog, entidades
from bccr_indicadores.client import BccrAuthError, BccrClient, BccrError, BccrNotFound

CACHE_TTL = 900.0


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    bccr_token: str = ""


def _puntos(s) -> list[dict]:
    return [{"fecha": p.fecha.isoformat(), "valor": p.valor} for p in s.puntos]


def create_app(client: BccrClient | None = None) -> FastAPI:
    cache: dict[tuple, tuple[float, object]] = {}

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.client = client or BccrClient(Settings().bccr_token)
        yield
        await app.state.client.aclose()

    app = FastAPI(title="BCCR Indicadores", lifespan=lifespan)

    async def cached(key: tuple, call):
        hit = cache.get(key)
        if hit and time.monotonic() - hit[0] < CACHE_TTL:
            return hit[1]
        try:
            value = await call()
        except BccrNotFound as e:
            raise HTTPException(404, f"no encontrado o sin datos: {e}") from e
        except BccrAuthError as e:
            raise HTTPException(502, f"el BCCR rechazó el token: {e}") from e
        except BccrError as e:
            raise HTTPException(502, str(e)) from e
        cache[key] = (time.monotonic(), value)
        return value

    def rango(desde: dt.date | None, hasta: dt.date | None) -> tuple[dt.date, dt.date]:
        hasta = hasta or dt.date.today()
        return desde or hasta - dt.timedelta(days=7), hasta

    @app.get("/catalogo/indicadores")
    async def buscar_indicadores(
        q: str = Query("", description="texto en nombre/descripción"), limit: int = 50
    ):
        found = catalog.search(catalog.indicadores(), q, ("nombre", "descripcion"), limit)
        return {"total": len(found), "indicadores": found}

    @app.get("/catalogo/cuadros")
    async def buscar_cuadros(q: str = "", limit: int = 50):
        found = catalog.search(catalog.cuadros(), q, ("titulo", "subtitulo", "contenedor"), limit)
        return {"total": len(found), "cuadros": found}

    @app.get("/indicadores/{codigo}")
    async def serie_indicador(
        codigo: str, desde: dt.date | None = None, hasta: dt.date | None = None, ultimo: bool = False
    ):
        d, h = rango(desde, hasta)
        s = await cached(("i", codigo, d, h), lambda: app.state.client.series(codigo, d, h))
        puntos = _puntos(s)
        return {"codigo": s.codigo, "nombre": s.nombre, "puntos": puntos[-1:] if ultimo else puntos}

    @app.get("/indicadores/{codigo}/metadata")
    async def metadata_indicador(codigo: str):
        return await cached(("m", codigo), lambda: app.state.client.metadata(codigo))

    @app.get("/cuadros/{cuadro}")
    async def serie_cuadro(
        cuadro: str, desde: dt.date | None = None, hasta: dt.date | None = None, ultimo: bool = False
    ):
        d, h = rango(desde, hasta)
        titulo, series = await cached(
            ("c", cuadro, d, h), lambda: app.state.client.cuadro_series(cuadro, d, h)
        )
        out = []
        for s in series:
            puntos = _puntos(s)
            out.append({"codigo": s.codigo, "nombre": s.nombre, "puntos": puntos[-1:] if ultimo else puntos})
        return {"cuadro": cuadro, "titulo": titulo, "indicadores": out}

    @app.get("/entidades")
    async def tipo_cambio_entidades(
        ordenar: str = Query("nombre", pattern="^(nombre|compra|venta|diferencial)$"),
    ):
        """Compra/venta de ventanilla de cada entidad cambiaria (cuadro 1015)."""
        lista = await cached(("e", dt.date.today()), lambda: entidades.vigentes(app.state.client))
        filas = [
            {
                "entidad": e.nombre,
                "compra": e.compra,
                "venta": e.venta,
                "diferencial": e.diferencial,
                "fecha": e.fecha.isoformat() if e.fecha else None,
            }
            for e in lista
        ]
        if ordenar == "compra":  # mejor para quien vende dólares: compra más alta primero
            filas.sort(key=lambda f: -(f["compra"] or 0))
        elif ordenar == "venta":  # mejor para quien compra dólares: venta más baja primero
            filas.sort(key=lambda f: f["venta"] if f["venta"] is not None else 1e9)
        elif ordenar == "diferencial":
            filas.sort(key=lambda f: f["diferencial"] if f["diferencial"] is not None else 1e9)
        return {"total": len(filas), "entidades": filas}

    return app


app = create_app()
