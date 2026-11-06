import datetime as dt

import httpx
import pytest
from fastapi.testclient import TestClient

from bccr_indicadores.api import create_app
from bccr_indicadores.client import BccrAuthError, BccrClient, BccrNotFound

OK = {
    "datos": [
        {
            "codigoIndicador": "3200",
            "nombreIndicador": "TC compra Coopenae",
            "series": [
                {"fecha": "2026-11-04", "valorDatoPorPeriodo": 446.0},
                {"fecha": "2026-11-05", "valorDatoPorPeriodo": 444.0},
            ],
        }
    ]
}
D = dt.date(2026, 11, 5)


def mk(handler, token="t"):
    return BccrClient(
        token, httpx.AsyncClient(transport=httpx.MockTransport(handler)), min_interval=0, max_retries=2
    )


async def test_series_parsea():
    s = await mk(lambda r: httpx.Response(200, json=OK)).series(3200, D, D)
    assert s.nombre == "TC compra Coopenae" and s.puntos[-1].valor == 444.0


async def test_sin_token_no_manda_header():
    seen = {}

    def h(r):
        seen.update(r.headers)
        return httpx.Response(200, json=OK)

    await mk(h, token=" ").series(3200, D, D)
    assert "authorization" not in seen


async def test_429_reintenta(monkeypatch):
    monkeypatch.setattr("asyncio.sleep", lambda *_: _noop())
    calls = []

    def h(r):
        calls.append(1)
        return httpx.Response(429 if len(calls) < 3 else 200, json=OK)

    assert (await mk(h).series(3200, D, D)).codigo == "3200"
    assert len(calls) == 3


async def _noop():
    return None


async def test_401_y_404():
    with pytest.raises(BccrAuthError):
        await mk(lambda r: httpx.Response(401)).series(1, D, D)
    with pytest.raises(BccrNotFound):
        await mk(lambda r: httpx.Response(404)).series(1, D, D)


def test_api_ultimo():
    client = mk(lambda r: httpx.Response(200, json=OK))
    with TestClient(create_app(client)) as c:
        body = c.get("/indicadores/3200?ultimo=true").json()
        assert body["puntos"] == [{"fecha": "2026-11-05", "valor": 444.0}]
        assert "3200" in c.get("/catalogo?q=coopenae").json()
