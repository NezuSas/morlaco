import http.client
import socket
import urllib.error

from morlaco import red


def test_que_errores_son_de_red():
    assert red.es_error_de_red(urllib.error.URLError(socket.gaierror(-3, "Temporary failure")))
    assert red.es_error_de_red(TimeoutError("timed out"))
    assert red.es_error_de_red(ConnectionResetError())
    assert red.es_error_de_red(http.client.RemoteDisconnected("cerró"))
    assert red.es_error_de_red(urllib.error.HTTPError("https://x", 503, "Unavailable", {}, None))
    assert not red.es_error_de_red(urllib.error.HTTPError("https://x", 404, "Not Found", {}, None))
    assert not red.es_error_de_red(ValueError("formato"))
    assert not red.es_error_de_red(KeyError("features"))


def test_el_error_final_nombra_el_servidor(monkeypatch):
    def urlopen(peticion, timeout):
        raise urllib.error.URLError(OSError(110, "Connection timed out"))

    monkeypatch.setattr(red.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(red.time, "sleep", lambda s: None)
    try:
        red.descargar("https://ide.cuenca.gob.ec/geoserver/ows?x=1", intentos=2)
    except urllib.error.URLError as error:
        assert "ide.cuenca.gob.ec" in str(error)
        assert red.es_error_de_red(error)
    else:
        raise AssertionError("debía fallar")


def test_un_http_error_conserva_su_codigo_y_nombra_el_servidor(monkeypatch):
    def urlopen(peticion, timeout):
        raise urllib.error.HTTPError(peticion.full_url, 504, "Gateway Timeout", None, None)

    monkeypatch.setattr(red.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(red.time, "sleep", lambda s: None)
    try:
        red.descargar("https://overpass-api.de/api/interpreter", intentos=1)
    except urllib.error.HTTPError as error:
        assert error.code == 504
        assert "overpass-api.de" in str(error)
    else:
        raise AssertionError("debía fallar")
