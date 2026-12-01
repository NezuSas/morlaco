"""Consultas a Overpass (OpenStreetMap) con servidores de respaldo.

El servidor principal (overpass-api.de) a veces no responde a los servidores de GitHub
("red inalcanzable" dos lunes seguidos en noviembre de 2026) o tarda demasiado cuando está
cargado. Si falla, se prueba con los espejos públicos que la comunidad de OpenStreetMap
mantiene, en orden; todos sirven los mismos datos (con minutos de atraso, a lo sumo).
"""

from __future__ import annotations

import urllib.error
from urllib.parse import urlencode

from morlaco import red

# En orden de prueba. Los espejos van de los que mejor respondieron a los de peor (probados
# el 30 de noviembre de 2026, con Overpass cargado): kumi.systems tardaba hasta agotar el
# tiempo, por eso va al final.
SERVIDORES = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
)


class RespuestaIncompleta(Exception):
    """Overpass respondió 200 pero avisa que la consulta no terminó (los datos vienen cortos)."""


def _incompleta(contenido: bytes) -> bool:
    # Cuando se le acaba el tiempo o la memoria, Overpass responde 200 con un "remark" de
    # "runtime error" y lo que alcanzó a juntar: tomarlo por bueno borraría medio Cuenca.
    final = contenido[-2000:]
    return b'"remark"' in final and b"runtime error" in final


def _vale_otro_servidor(error: BaseException) -> bool:
    if isinstance(error, RespuestaIncompleta):
        return True
    if isinstance(error, urllib.error.HTTPError) and error.code == 429:  # demasiadas consultas
        return True
    return red.es_error_de_red(error)


def consultar(consulta: str, descargar: red.Descargador = red.descargar) -> bytes:
    """El resultado de una consulta de Overpass, del primer servidor que responda bien.

    Con el descargador de verdad, el principal se reintenta una vez y los espejos se prueban
    una sola vez cada uno (si no, una caída de todos tardaría más que la tarea entera). Si
    ninguno responde, se lanza el error del principal: es el que importa revisar.
    """
    errores: list[BaseException] = []
    for i, servidor in enumerate(SERVIDORES):
        url = f"{servidor}?{urlencode({'data': consulta})}"
        try:
            if descargar is red.descargar:
                contenido = red.descargar(url, intentos=2 if i == 0 else 1)
            else:
                contenido = descargar(url)
            if _incompleta(contenido):
                raise RespuestaIncompleta(f"{servidor}: la consulta no terminó (runtime error)")
            return contenido
        except Exception as error:
            if not _vale_otro_servidor(error):
                raise
            errores.append(error)
    raise errores[0]
