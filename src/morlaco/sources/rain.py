"""The hourly rain forecast for downtown Cuenca, from Open-Meteo.

The app used to ask Open-Meteo from each phone, and its free service has a daily limit. Read here
a few times a day, one question serves everybody; the app asks on its own only if this copy is
missing or old.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from typing import Any

from morlaco import network
from morlaco.common import CUENCA_TZ, SourceResult
from morlaco.sources.base import Source

FILE = "clima/lluvia.json"
PAGE = "https://open-meteo.com/"
URL = (
    "https://api.open-meteo.com/v1/forecast?latitude=-2.9&longitude=-79.0"
    "&hourly=precipitation_probability,precipitation&forecast_days=3"
    "&timezone=America%2FGuayaquil"
)
FIELDS = ("time", "precipitation_probability", "precipitation")
#: How long a forecast is good enough not to publish another one.
FRESH = timedelta(hours=5)


def _now() -> datetime:
    return datetime.now(timezone.utc)


class RainSource(Source):
    """The forecast, hour by hour, of today and the next two days."""

    key = "lluvia"

    def __init__(
        self,
        download: network.Downloader = network.download,
        today: Callable[[], date] = date.today,
        now: Callable[[], datetime] = _now,
    ) -> None:
        super().__init__(download, today)
        self._now = now

    def fetch(self) -> SourceResult:
        hourly = json.loads(self._download(URL))["hourly"]
        lists = {field: hourly[field] for field in FIELDS}
        made = self._now().astimezone(CUENCA_TZ).replace(microsecond=0)
        hours = len(lists["time"])
        if any(len(values) != hours for values in lists.values()):
            raise ValueError("el pronóstico de lluvia vino incompleto")
        if made.strftime("%Y-%m-%dT%H:00") not in lists["time"]:
            raise ValueError("el pronóstico de lluvia no trae la hora actual")
        return SourceResult(files={FILE: self._file(lists, made)}, summary={"horas": hours})

    @staticmethod
    def _file(lists: dict[str, list[Any]], made: datetime) -> dict[str, Any]:
        return {
            "metadata": {
                "titulo": "Probabilidad de lluvia por horas en el centro de Cuenca",
                "fuente": "Open-Meteo (CC BY 4.0)",
                "pagina": PAGE,
                "generado": made.isoformat(),
                "nota": "Pronóstico de hoy y de los dos días siguientes, con la hora de Cuenca.",
            },
            # With Open-Meteo's own names: whoever reads its answer reads this file too.
            "hourly": lists,
        }


def is_fresh(forecast: dict[str, Any], now: datetime) -> bool:
    """Whether the published forecast still serves, so that no other is needed."""
    try:
        made = datetime.fromisoformat(forecast["metadata"]["generado"])
        return timedelta(0) <= now - made < FRESH
    except (KeyError, TypeError, ValueError):
        return False
