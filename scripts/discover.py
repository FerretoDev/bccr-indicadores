"""Descubre códigos de indicadores sondeando la API despacio (reanudable, respeta el 429).

Uso: uv run python scripts/discover.py 3150 3300     # rango [inicio, fin)
Guarda en data/catalog.json los códigos que responden, y en data/probed.json los ya sondeados.
"""

import asyncio
import datetime as dt
import json
import sys

from bccr_indicadores import catalog
from bccr_indicadores.api import Settings
from bccr_indicadores.client import BccrAuthError, BccrClient, BccrError, BccrNotFound

PROBED = catalog.CATALOG_PATH.with_name("probed.json")


async def main(start: int, end: int) -> None:
    probed = set(json.loads(PROBED.read_text())) if PROBED.exists() else set()
    found = catalog.load()
    client = BccrClient(Settings().bccr_token, min_interval=1.0)
    hoy = dt.date.today()
    try:
        for code in range(start, end):
            if str(code) in probed:
                continue
            try:
                s = await client.series(code, hoy - dt.timedelta(days=30), hoy)
                found[str(code)] = s.nombre
                print(code, s.nombre)
            except BccrNotFound:
                pass
            except BccrAuthError:
                print("token inválido: se detiene")
                break
            except BccrError as e:
                print(f"{code}: {e} — se detiene (reanuda más tarde)")
                break
            probed.add(str(code))
            if len(probed) % 20 == 0:
                catalog.save(found)
                PROBED.write_text(json.dumps(sorted(probed, key=int)))
    finally:
        catalog.save(found)
        PROBED.write_text(json.dumps(sorted(probed, key=int)))
        await client.aclose()


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1]), int(sys.argv[2])))
