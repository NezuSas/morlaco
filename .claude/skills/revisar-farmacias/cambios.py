"""Lista los cambios de farmacias sin revisar y qué cambió en OpenStreetMap en cada una.

Uso: python .claude/skills/revisar-farmacias/cambios.py [carpeta de datos]

Lee `ciudad/farmacias.json` (los cambios que anotó la actualización semanal) y
`manual/farmacias.json` (la fecha `revisado`). Para cada farmacia nueva, quitada o con
cambios posteriores a esa fecha, pide su historial a la API de OpenStreetMap y muestra las
etiquetas que cambiaron entre la versión anterior y la última, con quién y cuándo.
Imprime JSON (una farmacia por línea) para que lo lea una persona o un agente. Solo lee.
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

API = "https://api.openstreetmap.org/api/0.6"


def historial(osm: str) -> list[dict]:
    peticion = urllib.request.Request(
        f"{API}/{osm}/history.json", headers={"User-Agent": "Morlaco (revision de farmacias)"}
    )
    with urllib.request.urlopen(peticion, timeout=60) as respuesta:
        return json.loads(respuesta.read())["elements"]


def diferencias(antes: dict, despues: dict) -> dict:
    claves = sorted(set(antes) | set(despues))
    return {
        c: {"antes": antes.get(c), "despues": despues.get(c)}
        for c in claves
        if antes.get(c) != despues.get(c)
    }


def main() -> int:
    datos = Path(sys.argv[1] if len(sys.argv) > 1 else "datos")
    publicadas = json.loads((datos / "ciudad" / "farmacias.json").read_text(encoding="utf-8"))
    revisado = json.loads((datos / "manual" / "farmacias.json").read_text(encoding="utf-8"))[
        "revisado"
    ]
    meta = publicadas.get("metadata", {})
    sys.stdout.reconfigure(encoding="utf-8")
    cabecera = {"revisado": revisado, "detenidas": meta.get("detenidas")}
    print(json.dumps(cabecera, ensure_ascii=False))
    for cambio in meta.get("cambios") or []:
        if cambio.get("fecha", "") <= revisado:
            continue
        for tipo in ("nuevas", "quitadas", "cambiadas"):
            for farmacia in cambio.get(tipo, []):
                fila = {"fecha": cambio["fecha"], "tipo": tipo, **farmacia}
                fila["historial"] = f"https://www.openstreetmap.org/{farmacia['osm']}/history"
                try:
                    versiones = historial(farmacia["osm"])
                    ultima = versiones[-1]
                    anterior = versiones[-2] if len(versiones) > 1 else {}
                    fila["ultima_version"] = {
                        "version": ultima.get("version"),
                        "fecha": ultima.get("timestamp"),
                        "usuario": ultima.get("user"),
                        "changeset": f"https://www.openstreetmap.org/changeset/{ultima.get('changeset')}",
                        "borrada": ultima.get("visible") is False,
                    }
                    fila["etiquetas_cambiadas"] = diferencias(
                        anterior.get("tags", {}), ultima.get("tags", {})
                    )
                except (urllib.error.URLError, TimeoutError, KeyError, IndexError) as error:
                    fila["error"] = f"No se pudo leer el historial: {error}"
                print(json.dumps(fila, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
