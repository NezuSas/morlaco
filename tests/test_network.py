import http.client
import socket
import urllib.error

from morlaco import network


def test_which_errors_come_from_the_network():
    assert network.is_network_error(urllib.error.URLError(socket.gaierror(-3, "Temporary failure")))
    assert network.is_network_error(TimeoutError("timed out"))
    assert network.is_network_error(ConnectionResetError())
    assert network.is_network_error(http.client.RemoteDisconnected("closed"))
    assert network.is_network_error(
        urllib.error.HTTPError("https://x", 503, "Unavailable", {}, None)
    )
    assert not network.is_network_error(
        urllib.error.HTTPError("https://x", 404, "Not Found", {}, None)
    )
    assert not network.is_network_error(ValueError("format"))
    assert not network.is_network_error(KeyError("features"))


def test_the_final_error_names_the_server(monkeypatch):
    def urlopen(request, timeout):
        raise urllib.error.URLError(OSError(110, "Connection timed out"))

    monkeypatch.setattr(network.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(network.time, "sleep", lambda s: None)
    try:
        network.download("https://ide.cuenca.gob.ec/geoserver/ows?x=1", attempts=2)
    except urllib.error.URLError as error:
        assert "ide.cuenca.gob.ec" in str(error)
        assert network.is_network_error(error)
    else:
        raise AssertionError("it should have failed")


def test_an_http_error_keeps_its_code_and_names_the_server(monkeypatch):
    def urlopen(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 504, "Gateway Timeout", None, None)

    monkeypatch.setattr(network.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(network.time, "sleep", lambda s: None)
    try:
        network.download("https://overpass-api.de/api/interpreter", attempts=1)
    except urllib.error.HTTPError as error:
        assert error.code == 504
        assert "overpass-api.de" in str(error)
    else:
        raise AssertionError("it should have failed")
