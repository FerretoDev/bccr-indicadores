# bccr-indicadores

Async client and REST API for **any economic indicator of the Central Bank of Costa Rica (BCCR)**, including the exchange rate of each financial institution.

> Spanish version: [README.es.md](README.es.md)

```bash
cp .env.example .env            # set BCCR_TOKEN (Indicators site → My Profile → Generate token)
uv run uvicorn bccr_indicadores.api:app
uv run python scripts/download_raw.py    # downloads the official Excel files to data/raw/
uv run python scripts/build_catalog.py   # rebuilds the catalog from data/raw/*.xlsx
```

| Endpoint | What it returns |
|---|---|
| `GET /entidades?ordenar=nombre\|compra\|venta\|diferencial` | Over-the-counter buy/sell rates per institution (table 1015) |
| `GET /indicadores/{codigo}?desde=&hasta=&ultimo=` | Time series of any indicator |
| `GET /indicadores/{codigo}/metadata` | Frequency, unit, first and last data point |
| `GET /cuadros/{cuadro}` | All series of a table in a single request |
| `GET /cuadros/{cuadro}/metadata` | Metadata of every indicator in the table |
| `GET /preferencias/carpetas/{carpeta}[/metadata]` | Series / metadata of a MisPreferencias folder (the token owner's) |
| `GET /suscripcion?correo=` | Validates the subscription (`Usuario/ValideSuscripcion`, a POST at the BCCR) |
| `GET /catalogo/indicadores?q=` · `/catalogo/cuadros?q=` | Search across ~11,000 indicators and ~775 tables |

Based on the BCCR's *SDDE 2025 electronic standard*. The catalog is built from the official Excel files (`indicadoresEconomicos/descargar` and `cuadro/descargar`). The client spaces out requests and retries on HTTP 429.

## Development

```bash
uv sync
uv run pytest
uv run ruff check
```

Continuous integration runs ruff and pytest on every push and pull request, and a secret scan with gitleaks.
