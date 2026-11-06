import datetime as dt

import httpx
import pytest
from fastapi.testclient import TestClient

from bccr_indicadores import entidades
from bccr_indicadores.api import create_app
from bccr_indicadores.client import BccrAuthError, BccrClient, BccrNotFound

D = dt.date(2026, 11, 5)


def ind(codigo, nombre, valor, fecha="2026-11-05"):
    return {
        "codigoIndicador": codigo,
        "nombreIndicador": nombre,
        "series": [{"fecha": fecha, "valorDatoPorPeriodo": valor}],
    }


SERIE = {"datos": [ind("3200", "Tipo de cambio compra Coopenae", 444.0)]}
CUADRO = {
    "datos": [
        {
            "titulo": "Entidades",
            "periodicidad": "Diaria",
            "indicadores": [
                ind("1", "Tipo de cambio compra Banco A", 440.0),
                ind("2", "Tipo de cambio venta Banco A", 455.0),
                ind("3", "Tipo de cambio compra Coopenae", 444.0),
                ind("4", "Tipo de cambio venta Coopenae", 452.0),
                ind("5", "Diferencial cambiario Banco A", 15.0),
                ind("6", "Casa de Cambio Wiz Ltda. TC Compra", 441.0),
                ind("7", "Casa de Cambio Wiz Ltda. TC Venta", 453.0),
                ind("8", "Tipo de cambio venta Sin Dato", None),
            ],
        }
    ]
}


def mk(handler, token="t"):
    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return BccrClient(token, http, min_interval=0, max_retries=2)


async def test_series_parsea_y_usa_url_del_estandar():
    seen = {}

    def h(r):
        seen["path"] = r.url.path
        seen["q"] = dict(r.url.params)
        return httpx.Response(200, json=SERIE)

    s = await mk(h).series(3200, D, D)
    assert s.puntos[-1].valor == 444.0
    assert seen["path"].endswith("/Bccr.GE.SDDE.Publico.Indicadores.API/indicadoresEconomicos/3200/series")
    assert seen["q"] == {"fechaInicio": "2026/11/05", "fechaFin": "2026/11/05", "idioma": "ES"}


async def test_sin_token_no_manda_header():
    seen = {}

    def h(r):
        seen.update(r.headers)
        return httpx.Response(200, json=SERIE)

    await mk(h, token=" ").series(3200, D, D)
    assert "authorization" not in seen


async def test_429_reintenta(monkeypatch):
    async def nosleep(_):
        return None

    monkeypatch.setattr("asyncio.sleep", nosleep)
    calls = []

    def h(r):
        calls.append(1)
        return httpx.Response(429 if len(calls) < 3 else 200, json=SERIE)

    assert (await mk(h).series(3200, D, D)).codigo == "3200"
    assert len(calls) == 3


async def test_401_y_404():
    with pytest.raises(BccrAuthError):
        await mk(lambda r: httpx.Response(401)).series(1, D, D)
    with pytest.raises(BccrNotFound):
        await mk(lambda r: httpx.Response(404)).series(1, D, D)


async def test_entidades_une_compra_y_venta_e_ignora_diferenciales():
    _, series = await mk(lambda r: httpx.Response(200, json=CUADRO)).cuadro_series(1015, D, D)
    ents = {e.nombre: e for e in entidades.agrupar(series)}
    assert set(ents) == {"Banco A", "Coopenae", "Casa De Cambio Wiz Ltda"}
    assert ents["Banco A"].diferencial == 15.0
    assert ents["Casa De Cambio Wiz Ltda"].compra == 441.0


def test_api_endpoints():
    def h(r):
        return httpx.Response(200, json=CUADRO if "/cuadro/" in r.url.path else SERIE)

    with TestClient(create_app(mk(h))) as c:
        assert c.get("/indicadores/3200?ultimo=true").json()["puntos"][0]["valor"] == 444.0
        body = c.get("/entidades?ordenar=venta").json()
        assert body["entidades"][0]["entidad"] == "Coopenae"  # venta más baja
        assert c.get("/catalogo/cuadros?q=cambio").status_code == 200
