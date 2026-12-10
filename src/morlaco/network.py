"""HTTP downloads with retries. The only part that touches the network."""

from __future__ import annotations

import http.client
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from urllib.parse import urlsplit

from morlaco import __version__

USER_AGENT = f"Morlaco/{__version__} (datos abiertos de Cuenca)"

Downloader = Callable[[str], bytes]

# Connection failures: DNS, a server that does not answer or hangs up halfway.
NETWORK_ERRORS = (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException)


def download(url: str, *, timeout: float = 180, attempts: int = 3) -> bytes:
    """Download a URL and return its content.

    Retries on network failures and 5xx errors; a 4xx error is raised at once.
    """
    last_error: Exception | None = None
    for attempt in range(attempts):
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code < 500:
                raise
            last_error = error
        except NETWORK_ERRORS as error:
            last_error = error
        if attempt < attempts - 1:
            time.sleep(2**attempt)
    assert last_error is not None
    raise _with_server(last_error, url) from last_error


def _with_server(error: Exception, url: str) -> Exception:
    """The same error, with the server at the start of its message.

    A source downloads from several servers; without this, "Connection timed out" does not
    say which one it was (it happened with buses in November 2026)."""
    server = urlsplit(url).hostname or url
    if isinstance(error, urllib.error.HTTPError):
        return urllib.error.HTTPError(
            error.filename, error.code, f"{server}: {error.msg}", error.hdrs, None
        )
    if isinstance(error, urllib.error.URLError):
        return urllib.error.URLError(f"{server}: {error.reason}")
    try:
        return type(error)(f"{server}: {error}")
    except TypeError:  # an exception that is not built from a single text
        return error


def is_network_error(error: BaseException) -> bool:
    """Whether the error comes from the network (worth retrying) rather than from the data."""
    if isinstance(error, urllib.error.HTTPError):
        return error.code >= 500
    return isinstance(error, NETWORK_ERRORS)
