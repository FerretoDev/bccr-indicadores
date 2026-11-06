# bccr-indicadores

Cliente async y API REST para **cualquier indicador económico del BCCR** (tipo de cambio de entidades financieras incluido).

```bash
cp .env.example .env            # poner BCCR_TOKEN
uv run uvicorn bccr_indicadores.api:app
# GET /indicadores/3200?ultimo=true   GET /catalogo?q=coopenae
uv run python scripts/discover.py 3150 3300   # descubre códigos (lento y reanudable)
```

La API del BCCR no tiene catálogo y limita las peticiones (429): `discover.py` sondea 1 código/segundo,
guarda solo los que responden en `data/catalog.json` y recuerda lo ya sondeado.
