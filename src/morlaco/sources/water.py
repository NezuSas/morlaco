"""Water cut notices in Cuenca, found in the press.

ETAPA EP does not publish its cuts in a readable format: that section of its website has been
abandoned since February 2025 and it announces them on social media. El Mercurio does publish
each notice, with areas, date and hours. This source looks for recent articles whose headline
speaks of a water cut and stores them as *unconfirmed* notices. The page shows at once the ones
that quote ETAPA, marked "por confirmar" and linked to the article (a cut announced in the
afternoon for the next morning cannot wait for someone to read it); once a person reviews the
notice, they copy it to datos/manual/agua.json or discard it.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

from morlaco import network
from morlaco.common import SourceResult, strip_accents
from morlaco.sources import el_mercurio
from morlaco.sources.base import Source
from morlaco.sources.press import PressNoticesReader

DAYS = 21
# WordPress requires every word of the search: several precise searches cover more than a single
# one for "agua", which brings a hundred articles on any topic and does not reach back 3 weeks.
SEARCHES = ("corte agua", "cortes agua", "suspensión agua", "racionamiento agua", "ETAPA agua")
# The headline speaks of water and of being left without it.
_WATER = re.compile(r"\bagua\b")
_OUTAGE = re.compile(
    r"\b(corte|cortes|suspension|suspenden|suspendera|racionamiento|sin servicio|sin agua)\b"
)
# Other cantons with their own water company: neither ETAPA nor Cuenca.
_OTHER_CANTON = re.compile(
    r"\b(azogues|gualaceo|paute|giron|sigsig|biblian|canar|loja|quito|guayaquil)\b"
)


def is_outage_notice(title: str, content: str = "") -> bool:
    """Does the article announce a water cut in Cuenca? The headline decides."""
    headline = strip_accents(title.lower())
    if not (_WATER.search(headline) and _OUTAGE.search(headline)):
        return False
    if _OTHER_CANTON.search(headline):
        return False
    # An article about Cuenca names ETAPA or the city.
    body = strip_accents(content.lower())
    return "etapa" in body or "cuenca" in body or "cuenca" in headline


def parse_notes(content: bytes) -> list[dict[str, Any]]:
    """The water cut notices of a page of the API, newest first."""
    notices = [
        {
            **article.as_notice(),
            "menciona_etapa": "etapa" in strip_accents(article.body.lower()),
            **el_mercurio.read_schedule(article.body, article.published, article.title),
        }
        for article in el_mercurio.read_articles(content)
        if is_outage_notice(article.title, article.body)
    ]
    return sorted(notices, key=lambda n: n["publicado"], reverse=True)


def pending(notices: dict[str, Any], confirmed: dict[str, Any]) -> list[dict[str, Any]]:
    """The notices nobody has reviewed: neither copied as a cut nor discarded."""
    reviewed = {c.get("fuente", {}).get("url") for c in confirmed.get("cortes", [])}
    reviewed |= {d.get("enlace") for d in confirmed.get("descartados", [])}
    return [n for n in notices.get("avisos", []) if n.get("enlace") not in reviewed]


def unconfirmed(
    notices: dict[str, Any], confirmed: dict[str, Any], today: date
) -> list[dict[str, Any]]:
    """The notices the page shows without waiting for anyone: they quote ETAPA, are still
    pending and their cut has not passed. Without a date, they last two days from publication."""
    oldest = (today - timedelta(days=2)).isoformat()

    def is_current(notice: dict[str, Any]) -> bool:
        if last_day := notice.get("fecha_fin") or notice.get("fecha"):
            return last_day >= today.isoformat()
        return notice.get("publicado", "") >= oldest

    current = [n for n in pending(notices, confirmed) if n.get("menciona_etapa") and is_current(n)]
    return sorted(current, key=lambda n: (n.get("fecha") or n.get("publicado", ""), n["enlace"]))


class WaterNoticesSource(Source):
    """Water cut notices and, in the same pass, the other press notices (road closures and power
    cuts): they share the API and so are checked as often as the water."""

    key = "agua"

    def __init__(
        self,
        download: network.Downloader = network.download,
        today: Callable[[], date] = date.today,
    ) -> None:
        super().__init__(download, today)
        self._press = PressNoticesReader(download, today)

    def fetch(self) -> SourceResult:
        start = self._today() - timedelta(days=DAYS)
        notices = el_mercurio.search_notices(self._download, SEARCHES, start, parse_notes)
        press_files = self._press.read()
        return SourceResult(
            files={"agua/avisos.json": self._file(notices, start), **press_files},
            summary={"avisos": len(notices), **self._press_summary(press_files)},
        )

    @staticmethod
    def _file(notices: list[dict[str, Any]], start: date) -> dict[str, Any]:
        return el_mercurio.notices_file(
            "Avisos de cortes de agua por confirmar",
            "Notas cuyo título anuncia un corte de agua. Las que citan a ETAPA se "
            "muestran en la página como 'por confirmar' hasta que pasa su fecha; una persona las "
            "lee y copia los cortes confirmados a datos/manual/agua.json o las descarta. La fecha "
            "y el horario se leen de la nota automáticamente y pueden faltar. Si dura varios días, "
            "fecha es el primero y fecha_fin, el último.",
            notices,
            start,
        )

    @staticmethod
    def _press_summary(press_files: dict[str, Any]) -> dict[str, int]:
        """How many notices each press file has: 'movilidad/cierres.json' -> cierres_movilidad."""
        summary = {}
        for path, content in press_files.items():
            folder, name = path.split("/")
            summary[f"{name.removesuffix('.json')}_{folder}"] = len(content["avisos"])
        return summary
