"""The Cuenca en Datos portal: the city government's open data, a CKAN with an API."""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urlencode

from morlaco import network
from morlaco.common import decode

CKAN = "https://cuencaendatos.cuenca.gob.ec"


def package_record(download: network.Downloader, identifier: str) -> dict[str, Any]:
    """The record of a CKAN dataset."""
    url = f"{CKAN}/api/3/action/package_show?{urlencode({'id': identifier})}"
    # The record is a small JSON: if the portal does not answer in 30 s, it never will. With the
    # normal wait, an unreachable portal (as from GitHub in November 2026) wasted 18 minutes of
    # the job on retries.
    response = json.loads(decode(download_briefly(download, url, timeout=30)))
    if not response.get("success"):
        raise ValueError(f"CKAN no devolvió el conjunto {identifier}")
    return response["result"]


def latest_csv(package: dict[str, Any]) -> dict[str, Any]:
    """The most recent CSV resource of a CKAN dataset."""
    csvs = [r for r in package.get("resources", []) if (r.get("format") or "").upper() == "CSV"]
    if not csvs:
        raise ValueError(f"El conjunto {package.get('name')!r} no tiene CSV")
    return max(csvs, key=lambda r: r.get("created") or "")


def package_metadata(package: dict[str, Any], resource: dict[str, Any]) -> dict[str, Any]:
    """What a published file says about the dataset it comes from."""
    return {
        "titulo": package.get("title"),
        "fuente": "GAD Municipal del cantón Cuenca, portal Cuenca en Datos",
        "pagina": f"{CKAN}/dataset/{package.get('name') or package.get('id')}",
        "datos": resource.get("url"),
        "archivo": resource.get("name"),
        "licencia": package.get("license_title") or "No indicada en el portal",
    }


def fix_coordinate(text: str, integer_digits: int) -> float:
    """Recovers a coordinate with thousands separators: '-2.895.956' -> -2.895956.

    Every separator is removed and the decimal point goes after the expected integer digits (1
    for Cuenca's latitude, 2 for its longitude).
    """
    cleaned = text.strip()
    digits = re.sub(r"\D", "", cleaned)
    if len(digits) <= integer_digits:
        raise ValueError(f"Coordenada sin decimales: {text!r}")
    value = float(f"{digits[:integer_digits]}.{digits[integer_digits:]}")
    return -value if cleaned.startswith("-") else value


def download_briefly(download: network.Downloader, url: str, timeout: float) -> bytes:
    """Downloads with a short wait. An injected downloader decides its own waits."""
    if download is network.download:
        return network.download(url, timeout=timeout, attempts=2)
    return download(url)
