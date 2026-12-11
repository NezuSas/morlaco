"""Press notices nobody publishes as open data: road closures and power cuts.

Like the water cuts (water.py), they come from El Mercurio: recent articles whose headline
announces a road closure or a power cut in Cuenca are stored with their link. They are
*unreviewed* notices: the page shows them as such, with the headline and the link to the article,
and claims nothing on its own.

- Road closures and detours: the city and EMOV announce them for parades, works and events, in
  press releases the newspaper picks up.
- Power cuts: Centro Sur stopped publishing its Cuenca schedule in July 2026; meanwhile, the
  press is where they are announced.

These notices are downloaded along with the water ones (same API, same pass).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from morlaco import network
from morlaco.common import strip_accents
from morlaco.sources import el_mercurio

DAYS = 21
# Cities and cantons the newspaper also covers: their closure or cut is not in Cuenca.
_OTHER_PLACE = re.compile(
    r"\b(guayaquil|quito|loja|azogues|machala|ambato|manta|gualaceo|paute|canar|galapagos)\b"
)

CLOSURE_SEARCHES = ("cierre vías", "cierre vial", "cierres viales", "vías cerradas", "desvíos")
_CLOSURE = re.compile(
    r"\b(cierre|cierres|cierran|cerrara|cerraran|cerrado|cerrada|cerrados|cerradas|"
    r"desvio|desvios|restriccion vehicular)\b"
)
_ROAD = re.compile(
    r"\b(via|vias|vial|viales|calle|calles|avenida|av|transito|tramo|puente|buses|circulacion)\b"
)

POWER_SEARCHES = ("cortes energía", "corte luz", "cortes luz", "suspensión energía", "Centro Sur")
_OUTAGE = re.compile(
    r"\b(corte|cortes|suspension|suspensiones|apagon|apagones|sin luz|sin energia)\b"
)
_POWER = re.compile(r"\b(luz|energia|electrico|electrica|electricos|electricas)\b")
# "No habrá cortes": the article denies a cut instead of announcing one.
_DENIAL = re.compile(r"\b(no habra|descarta|descartan|niega|niegan)\b")


def is_road_closure(title: str, content: str = "") -> bool:
    """Does the article announce a road closure or a detour in Cuenca? The headline decides."""
    headline = strip_accents(title.lower())
    if not (_CLOSURE.search(headline) and _ROAD.search(headline)):
        return False
    if _OTHER_PLACE.search(headline):
        return False
    return "cuenca" in headline or "cuenca" in strip_accents(content.lower())


def is_power_outage(title: str, content: str = "") -> bool:
    """Does the article announce power cuts that reach Cuenca? The headline decides."""
    headline = strip_accents(title.lower())
    if not (_OUTAGE.search(headline) and _POWER.search(headline)):
        return False
    if _OTHER_PLACE.search(headline) or _DENIAL.search(headline):
        return False
    body = strip_accents(content.lower())
    return any(place in headline or place in body for place in ("cuenca", "azuay", "centro sur"))


@dataclass(frozen=True)
class PressTopic:
    """A kind of notice: where it is saved, how it is searched and how it is recognized."""

    path: str
    title: str
    note: str
    searches: tuple[str, ...]
    is_notice: Callable[[str, str], bool]
    #: Field that says whether the article names the company in charge, and its name.
    mention_field: str
    company: str

    def parse_notes(self, content: bytes) -> list[dict[str, Any]]:
        """The notices of a page of the API."""
        return [
            {
                **article.as_notice(),
                self.mention_field: self._mentions_company(article.body),
                **el_mercurio.read_schedule(article.body, article.published, article.title),
            }
            for article in el_mercurio.read_articles(content)
            if self.is_notice(article.title, article.body)
        ]

    def _mentions_company(self, body: str) -> bool:
        # "CentroSur" and "Centro Sur" are the same company.
        return self.company in strip_accents(body.lower()).replace("centrosur", "centro sur")


TOPICS = (
    PressTopic(
        path="movilidad/cierres.json",
        title="Cierres de vías y desvíos anunciados en la prensa",
        note="Notas cuyo título anuncia un cierre de vías o un desvío en Cuenca. Sin revisar: la "
        "página las muestra con su título y su enlace. La fecha y el horario se leen de la "
        "nota automáticamente y pueden faltar. Si dura varios días, fecha es el primero y "
        "fecha_fin, el último.",
        searches=CLOSURE_SEARCHES,
        is_notice=is_road_closure,
        mention_field="menciona_emov",
        company="emov",
    ),
    PressTopic(
        path="luz/avisos.json",
        title="Avisos de cortes de luz en la prensa",
        note="Notas cuyo título anuncia cortes de energía que tocan a Cuenca o al Azuay. Sin "
        "revisar: la página muestra las que citan a la Centro Sur, con su enlace. La fecha y "
        "el horario se leen de la nota automáticamente y pueden faltar. Si dura varios días, "
        "fecha es el primero y fecha_fin, el último.",
        searches=POWER_SEARCHES,
        is_notice=is_power_outage,
        mention_field="menciona_centrosur",
        company="centro sur",
    ),
)


class PressNoticesReader:
    """Reads every press topic into its data file."""

    def __init__(
        self,
        download: network.Downloader = network.download,
        today: Callable[[], date] = date.today,
        topics: tuple[PressTopic, ...] = TOPICS,
    ) -> None:
        self._download = download
        self._today = today
        self._topics = topics

    def read(self) -> dict[str, Any]:
        """The notice files: {path: content}. If a topic fails, the others still come out."""
        start = self._today() - timedelta(days=DAYS)
        files: dict[str, Any] = {}
        for topic in self._topics:
            try:
                notices = el_mercurio.search_notices(
                    self._download, topic.searches, start, topic.parse_notes
                )
            except Exception:  # noqa: BLE001, S112 (a failing topic stops neither the rest nor the water)
                continue
            files[topic.path] = el_mercurio.notices_file(topic.title, topic.note, notices, start)
        return files
