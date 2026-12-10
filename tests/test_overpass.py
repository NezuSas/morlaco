import json
import urllib.error

import pytest

from morlaco.sources import overpass

GOOD = json.dumps({"elements": [{"type": "node", "id": 1}]}).encode()
TRUNCATED = json.dumps(
    {"elements": [], "remark": "runtime error: Query timed out after 26 seconds."}
).encode()
ERROR_PAGE = b"<!DOCTYPE html><html><body>Error</body></html>"


def server(url):
    return next(s for s in overpass.SERVERS if url.startswith(s))


def test_mirrors_are_not_tried_when_the_main_server_answers():
    requested = []

    def fake(url):
        requested.append(server(url))
        return GOOD

    assert overpass.run_query("[out:json];node(1);out;", fake) == GOOD
    assert requested == [overpass.SERVERS[0]]


def test_the_next_server_is_used_when_the_main_one_does_not_answer():
    requested = []

    def fake(url):
        requested.append(server(url))
        if len(requested) == 1:
            raise urllib.error.URLError(OSError(101, "Network is unreachable"))
        return GOOD

    assert overpass.run_query("x", fake) == GOOD
    assert requested == list(overpass.SERVERS[:2])


def test_a_response_cut_short_by_a_timeout_is_rejected():
    # Overpass answers 200 with a "runtime error": accepting it would erase the streets.
    responses = iter([TRUNCATED, GOOD])
    assert overpass.run_query("x", lambda url: next(responses)) == GOOD


@pytest.mark.parametrize("bad", [ERROR_PAGE, b"", GOOD[:-5]])
def test_an_error_page_sent_as_a_good_answer_moves_on_to_the_next_server(bad):
    # In December 2026 two mirrors answered 200 with an HTML error page.
    responses = iter([urllib.error.URLError("red inalcanzable"), bad, GOOD])

    def fake(url):
        response = next(responses)
        if isinstance(response, Exception):
            raise response
        return response

    assert overpass.run_query("x", fake) == GOOD


def test_an_error_page_from_every_server_names_the_server():
    with pytest.raises(overpass.UnusableResponse) as caught:
        overpass.run_query("x", lambda url: ERROR_PAGE)
    for address in overpass.SERVERS:
        assert address in str(caught.value)


def test_too_many_requests_also_moves_on_to_the_next_server():
    responses = iter([urllib.error.HTTPError("u", 429, "Too Many Requests", None, None), GOOD])

    def fake(url):
        response = next(responses)
        if isinstance(response, Exception):
            raise response
        return response

    assert overpass.run_query("x", fake) == GOOD


def test_the_main_server_error_is_raised_when_none_answers():
    errors = [urllib.error.URLError(f"falla {i}") for i in range(len(overpass.SERVERS))]
    calls = iter(errors)

    def fake(url):
        raise next(calls)

    with pytest.raises(urllib.error.URLError) as caught:
        overpass.run_query("x", fake)
    # Same type as the main server's, which goes first, plus what each mirror said.
    assert caught.value.__cause__ is errors[0]
    message = str(caught.value)
    assert message.index("falla 0") < message.index("espejos")
    for i in range(1, len(overpass.SERVERS)):
        assert f"falla {i}" in message


def test_a_mirror_http_error_also_shows_in_the_message():
    mirror = urllib.error.HTTPError("u", 504, "Gateway Time-out", None, None)
    calls = iter([urllib.error.URLError("red inalcanzable")] + [mirror] * 3)

    def fake(url):
        raise next(calls)

    with pytest.raises(urllib.error.URLError) as caught:
        overpass.run_query("x", fake)
    assert "red inalcanzable" in str(caught.value)
    assert "HTTP 504 Gateway Time-out" in str(caught.value)


def test_a_query_error_is_not_hidden_by_another_server():
    # A 400 is the query's fault: every server would say the same.
    requested = []

    def fake(url):
        requested.append(url)
        raise urllib.error.HTTPError(url, 400, "Bad Request", None, None)

    with pytest.raises(urllib.error.HTTPError):
        overpass.run_query("x", fake)
    assert len(requested) == 1
