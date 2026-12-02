import json
import urllib.error

import pytest

from morlaco.fuentes import overpass

BUENA = json.dumps({"elements": [{"type": "node", "id": 1}]}).encode()
CORTADA = json.dumps(
    {"elements": [], "remark": "runtime error: Query timed out after 26 seconds."}
).encode()


def servidor(url):
    return next(s for s in overpass.SERVIDORES if url.startswith(s))


def test_si_el_principal_responde_no_se_prueban_los_espejos():
    pedidas = []

    def falso(url):
        pedidas.append(servidor(url))
        return BUENA

    assert overpass.consultar("[out:json];node(1);out;", falso) == BUENA
    assert pedidas == [overpass.SERVIDORES[0]]


def test_si_el_principal_no_responde_se_usa_el_siguiente():
    pedidas = []

    def falso(url):
        pedidas.append(servidor(url))
        if len(pedidas) == 1:
            raise urllib.error.URLError(OSError(101, "Network is unreachable"))
        return BUENA

    assert overpass.consultar("x", falso) == BUENA
    assert pedidas == list(overpass.SERVIDORES[:2])


def test_una_respuesta_cortada_por_tiempo_no_vale():
    # Overpass responde 200 con un "runtime error": tomarla borraría las calles.
    respuestas = iter([CORTADA, BUENA])
    assert overpass.consultar("x", lambda url: next(respuestas)) == BUENA


def test_demasiadas_consultas_tambien_pasa_al_siguiente():
    respuestas = iter([urllib.error.HTTPError("u", 429, "Too Many Requests", None, None), BUENA])

    def falso(url):
        r = next(respuestas)
        if isinstance(r, Exception):
            raise r
        return r

    assert overpass.consultar("x", falso) == BUENA


def test_si_ninguno_responde_se_lanza_el_error_del_principal():
    errores = [urllib.error.URLError(f"falla {i}") for i in range(len(overpass.SERVIDORES))]
    llamadas = iter(errores)

    def falso(url):
        raise next(llamadas)

    with pytest.raises(urllib.error.URLError) as atrapado:
        overpass.consultar("x", falso)
    # Del mismo tipo que el del principal, que va primero, y con lo que dijo cada espejo.
    assert atrapado.value.__cause__ is errores[0]
    mensaje = str(atrapado.value)
    assert mensaje.index("falla 0") < mensaje.index("espejos")
    for i in range(1, len(overpass.SERVIDORES)):
        assert f"falla {i}" in mensaje


def test_un_espejo_con_http_error_tambien_sale_en_el_mensaje():
    espejo = urllib.error.HTTPError("u", 504, "Gateway Time-out", None, None)
    llamadas = iter([urllib.error.URLError("red inalcanzable")] + [espejo] * 3)

    def falso(url):
        raise next(llamadas)

    with pytest.raises(urllib.error.URLError) as atrapado:
        overpass.consultar("x", falso)
    assert "red inalcanzable" in str(atrapado.value)
    assert "HTTP 504 Gateway Time-out" in str(atrapado.value)


def test_un_error_de_la_consulta_no_se_disimula_con_otro_servidor():
    # Un 400 es culpa de la consulta: todos los servidores dirían lo mismo.
    pedidas = []

    def falso(url):
        pedidas.append(url)
        raise urllib.error.HTTPError(url, 400, "Bad Request", None, None)

    with pytest.raises(urllib.error.HTTPError):
        overpass.consultar("x", falso)
    assert len(pedidas) == 1
