# Propuesta: publicar `bccr-indicadores` como librería en PyPI

- **Estado:** borrador, sin decisión
- **Fecha:** 2026-12-19
- **Objetivo:** decidir si vale la pena publicar este proyecto como paquete instalable y, si sí, en qué forma.

## 1. Contexto

Hoy `bccr-indicadores` es un cliente async y una API REST que consumen mis propias apps (Finora y el bot de Firefly). Funciona como infraestructura personal: cada app le pide los datos a mi API en vez de hablar cada una con el BCCR.

Publicarlo en PyPI permitiría `pip install bccr-indicadores` y que esas apps lo usen como dependencia normal. Pero no es el único proyecto de su tipo, así que primero hay que ver si aporta algo distinto.

## 2. Qué ya existe

| Proyecto | Lenguaje | Qué hace | Notas |
| :--- | :--- | :--- | :--- |
| [`bccr`](https://pypi.org/project/bccr/) (Randall Romero-Aguilar) | Python | Descarga indicadores a un DataFrame de pandas; busca códigos por descripción | Activo: en ago-2026 se adaptó al sitio nuevo del BCCR. Síncrono. |
| [`bccr-exchange-rates`](https://pypi.org/project/bccr-exchange-rates/) | Python | Tipo de cambio por entidad financiera (39+ entidades) | Usa scraping, no el servicio web. Solapa con `/entidades`. |
| [`bccr-indicadores-economicos`](https://www.npmjs.com/package/bccr-indicadores-economicos) | JavaScript | Cliente del servicio web oficial | Requiere correo y token. |

**Conclusión:** "cliente de indicadores del BCCR para Python" ya existe y está mantenido. Publicar otro igual no aporta.

## 3. Qué tendría de distinto este proyecto

1. **Async nativo** (`httpx`), útil en apps FastAPI o bots que ya corren en un event loop. `bccr` es síncrono.
2. **Microservicio REST opcional**, para que apps en cualquier lenguaje usen los datos sin tocar el BCCR.
3. **Catálogo local** de ~11 mil indicadores y ~775 cuadros, que se puede buscar sin red, y consulta de un cuadro completo en una sola petición.
4. **Tipos y errores claros:** `Series`, `Point`, `BccrAuthError`, `BccrNotFound`.
5. **Ritmo entre peticiones y reintento** cuando el BCCR responde 429.

Posicionamiento posible: *"cliente async y microservicio para los indicadores del BCCR"*, no *"el cliente del BCCR"*.

## 4. Opciones

| Opción | Esfuerzo | Valor para mí | Valor para otros |
| :--- | :---: | :--- | :--- |
| **A. Dejarlo como está** (repo + servicio propio) | Ninguno | Alto: ya lo uso | Bajo |
| **B. Publicar en PyPI con posicionamiento propio** | Medio | Alto: dependencia limpia en mis apps y buena señal en el portafolio | Medio: nicho async/REST |
| **C. Contribuir a `bccr`** lo que le falta (async, catálogo) | Medio, depende del autor | Medio | Alto: llega a sus usuarios |

## 5. Diseño propuesto (si se elige B)

**Primero la librería, el servidor como extra**, como `fredapi` para FRED: API oficial con token, sin scraping.

```bash
pip install bccr-indicadores          # librería: httpx, sin servidor
pip install bccr-indicadores[pandas]  # .to_frame() a DataFrame
pip install bccr-indicadores[api]     # FastAPI + uvicorn: microservicio REST
```

```python
from bccr_indicadores import BccrClient, catalogo

async with BccrClient(token=...) as bccr:
    serie = await bccr.series(317, desde=date(2024, 1, 1), hasta=date.today())
    df = serie.to_frame()            # con el extra [pandas]

catalogo.buscar("tipo de cambio")    # sin red
```

Una interfaz síncrona fina (`bccr_indicadores.sync`) para notebooks es opcional; ese uso ya lo cubre `bccr`.

## 6. Trabajo pendiente antes de publicar

**Bloqueante**

- [ ] **Empaquetar el catálogo.** `catalog.py` lee `data/` relativo al repo, y el wheel actual no incluye los JSON. Instalado desde PyPI, el catálogo queda vacío **sin dar error**. Hay que moverlo a `src/bccr_indicadores/data/` y leerlo con `importlib.resources`.
- [ ] **Separar dependencias:** núcleo (`httpx`); extras `api` (`fastapi`, `uvicorn`, `pydantic-settings`) y `pandas`. `openpyxl` solo hace falta para `scripts/build_catalog.py`, así que va en el grupo dev.
- [ ] **Test contra el BCCR real**, marcado y omitido si no hay `BCCR_TOKEN`, para enterarme si el BCCR cambia algo (en 2026 ya retiró el servicio viejo).

**Importante**

- [ ] Sacar `data/raw/*.xlsx` del repo y dejar solo los JSON generados, más un script que descarga los Excel con poca frecuencia y caché.
- [ ] Context manager async (`async with`) y `to_frame()`.
- [ ] README: aviso de que no es oficial, el BCCR como fuente de los datos, comparación honesta con `bccr`, y que cada usuario usa su propio token.
- [ ] Publicar con *Trusted Publishing* desde GitHub Actions, sin tokens de PyPI en el repo.
- [ ] Versionado semántico y CHANGELOG.

## 7. Riesgos y límites

- **Token del BCCR:** está ligado al correo de quien lo genera. La librería nunca debe traer un token incluido, y un servidor público no debe usar el mío.
- **Términos del BCCR:** permiten usar la información para fines personales, empresariales u organizacionales. Antes de publicar, revisar la página completa de términos de uso.
- **Mantenimiento:** si el BCCR cambia su API, otros dependerían de mí para arreglarlo.
- **Nombre:** `bccr-indicadores` está libre en PyPI al 2026-12-19, pero es muy parecido a `bccr` y a `bccr-indicadores-economicos` (npm).

## 8. Cómo decidir

Publicar (opción B) si se cumplen las tres:

1. Mis apps se beneficiarían de instalarlo como dependencia en vez de copiar código o depender del servicio.
2. Estoy dispuesto a mantenerlo cuando el BCCR cambie algo.
3. Las tareas bloqueantes de la sección 6 están hechas.

Si solo se cumple la primera, conviene la opción A más empaquetarlo para uso privado (instalación desde git: `pip install git+https://github.com/FerretoDev/bccr-indicadores`).
