"""Overpass (OpenStreetMap) queries, with fallback servers.

The main server (overpass-api.de) sometimes does not answer GitHub's servers ("network is
unreachable" two Mondays in a row in November 2026) or takes too long under load. When it
fails, the public mirrors kept by the OpenStreetMap community are tried in order; they all
serve the same data (a few minutes behind at most).
"""

from __future__ import annotations

import urllib.error
from urllib.parse import urlencode

from morlaco import network

# In the order they are tried. Mirrors go from the most to the least responsive (tested on
# 30 November 2026, with Overpass under load): kumi.systems ran until it timed out, so it
# goes last.
SERVERS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
)


class IncompleteResponse(Exception):
    """Overpass answered 200 but warns that the query did not finish (the data is cut short)."""


def _incomplete(content: bytes) -> bool:
    # When it runs out of time or memory, Overpass answers 200 with a "runtime error" remark
    # and whatever it had gathered: accepting that would erase half of Cuenca.
    tail = content[-2000:]
    return b'"remark"' in tail and b"runtime error" in tail


def _worth_another_server(error: BaseException) -> bool:
    if isinstance(error, IncompleteResponse):
        return True
    if isinstance(error, urllib.error.HTTPError) and error.code == 429:  # too many requests
        return True
    return network.is_network_error(error)


def run_query(query: str, download: network.Downloader = network.download) -> bytes:
    """The result of an Overpass query, from the first server that answers properly.

    With the real downloader the main server is retried once and each mirror is tried only
    once (otherwise an outage of all of them would outlast the whole job). If none answers,
    the main server's error is raised (same type, so the job knows whether to retry), with
    what each mirror said at the end of the message.
    """
    errors: list[BaseException] = []
    for i, server in enumerate(SERVERS):
        url = f"{server}?{urlencode({'data': query})}"
        try:
            if download is network.download:
                content = network.download(url, attempts=2 if i == 0 else 1)
            else:
                content = download(url)
            if _incomplete(content):
                raise IncompleteResponse(f"{server}: la consulta no terminó (runtime error)")
            return content
        except Exception as error:
            if not _worth_another_server(error):
                raise
            errors.append(error)
    raise _with_mirrors(errors[0], errors[1:]) from errors[0]


def _describe(error: BaseException) -> str:
    if isinstance(error, urllib.error.HTTPError):
        return f"HTTP {error.code} {error.msg}"
    if isinstance(error, urllib.error.URLError):
        return str(error.reason)
    return str(error)


def _with_mirrors(main_error: BaseException, mirrors: list[BaseException]) -> BaseException:
    """The main server's error, plus what each mirror answered.

    In December 2026 the main server did not answer GitHub, and nothing showed that the
    mirrors were timing out."""
    if not mirrors:
        return main_error
    text = f"{_describe(main_error)} (espejos: {'; '.join(_describe(e) for e in mirrors)})"
    if isinstance(main_error, urllib.error.HTTPError):
        return urllib.error.HTTPError(
            main_error.filename, main_error.code, text, main_error.hdrs, None
        )
    if isinstance(main_error, urllib.error.URLError):
        return urllib.error.URLError(text)
    try:
        return type(main_error)(text)
    except Exception:
        return main_error
