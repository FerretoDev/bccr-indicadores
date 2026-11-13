# bccr-indicadores

> English version: [README.md](README.md)

Cliente async y API REST para **cualquier indicador económico del BCCR** (tipo de cambio de entidades financieras incluido).

```bash
cp .env.example .env            # poner BCCR_TOKEN (sitio de Indicadores → Mi Perfil → Generar token)
uv run uvicorn bccr_indicadores.api:app
uv run python scripts/build_catalog.py   # regenera el catálogo desde data/raw/*.xlsx
```

| Endpoint | Qué devuelve |
|---|---|
| `GET /entidades?ordenar=nombre\|compra\|venta\|diferencial` | Compra/venta de ventanilla por entidad (cuadro 1015) |
| `GET /indicadores/{codigo}?desde=&hasta=&ultimo=` | Serie de cualquier indicador |
| `GET /indicadores/{codigo}/metadata` | Periodicidad, unidad, primer y último dato |
| `GET /cuadros/{cuadro}` | Todas las series de un cuadro en una petición |
| `GET /catalogo/indicadores?q=` · `/catalogo/cuadros?q=` | Búsqueda en ~11 mil indicadores y ~775 cuadros |

Basado en el *Estándar electrónico SDDE 2025* del BCCR. El catálogo sale de los Excel oficiales
(`indicadoresEconomicos/descargar` y `cuadro/descargar`). Cliente con espaciado entre peticiones y reintento ante 429.
