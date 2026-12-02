"""Descargas HTTP con reintentos. Es la única parte que toca la red."""

from __future__ import annotations

import http.client
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from urllib.parse import urlsplit

from morlaco import __version__

USER_AGENT = f"Morlaco/{__version__} (datos abiertos de Cuenca)"

Descargador = Callable[[str], bytes]

# Fallos de conexión: DNS, servidor que no responde o que corta a medias.
ERRORES_DE_RED = (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException)


def descargar(url: str, *, timeout: float = 180, intentos: int = 3) -> bytes:
    """Descarga una URL y devuelve su contenido.

    Reintenta ante fallos de red o errores 5xx; un error 4xx se lanza enseguida.
    """
    ultimo_error: Exception | None = None
    for intento in range(intentos):
        peticion = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(peticion, timeout=timeout) as respuesta:
                return respuesta.read()
        except urllib.error.HTTPError as error:
            if error.code < 500:
                raise
            ultimo_error = error
        except ERRORES_DE_RED as error:
            ultimo_error = error
        if intento < intentos - 1:
            time.sleep(2**intento)
    assert ultimo_error is not None
    raise _con_servidor(ultimo_error, url) from ultimo_error


def _con_servidor(error: Exception, url: str) -> Exception:
    """El mismo error, con el servidor al principio del mensaje.

    Una fuente descarga de varios servidores; sin esto, "Connection timed out" no dice cuál
    fue (pasó con buses en noviembre de 2026)."""
    servidor = urlsplit(url).hostname or url
    if isinstance(error, urllib.error.HTTPError):
        return urllib.error.HTTPError(
            error.filename, error.code, f"{servidor}: {error.msg}", error.hdrs, None
        )
    if isinstance(error, urllib.error.URLError):
        return urllib.error.URLError(f"{servidor}: {error.reason}")
    try:
        return type(error)(f"{servidor}: {error}")
    except TypeError:  # una excepción que no se construye con un solo texto
        return error


def es_error_de_red(error: BaseException) -> bool:
    """Dice si el error viene de la red (vale la pena reintentar) y no de los datos."""
    if isinstance(error, urllib.error.HTTPError):
        return error.code >= 500
    return isinstance(error, ERRORES_DE_RED)
