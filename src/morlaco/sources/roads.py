"""The state of the highways out of Cuenca, from the press.

The ECU 911 publishes a daily road report on social media; El Mercurio copies it into an article
("Así están las vías de Azuay y Cañar") and also tells when a highway closes or opens again. Here
those articles of today and yesterday are read, and only the highways that are closed or partly
open are published. A highway an article says nothing clear about does not come out: nothing is
guessed.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from morlaco import network
from morlaco.common import strip_accents
from morlaco.sources import el_mercurio

PATH = "movilidad/carreteras.json"
SEARCHES = ("vías Azuay", "vía Cuenca Molleturo", "vía Cuenca Girón Pasaje")
_DAYS = 1
_DASH = r"\s*[-–—]\s*"

#: The ten state highways of the ECU 911 report, and how the newspaper writes them.
ROADS = {
    "Cuenca – Molleturo – Naranjal": rf"cuenca{_DASH}molleturo(?:{_DASH}(?:naranjal|el empalme))?",
    "Cuenca – Girón – Pasaje": rf"cuenca{_DASH}giron{_DASH}pasaje",
    "Paute – Guarumales – Méndez": rf"paute{_DASH}guarumales{_DASH}mendez",
    "Cuenca – Gualaceo – Limón": rf"gualaceo{_DASH}(?:plan de milagro{_DASH})?limon",
    "Cuenca – Lumagpamba – Gualaceo": rf"cuenca{_DASH}lumag?pamba{_DASH}gualaceo",
    "Cuenca – Sígsig – Matanga": rf"cuenca{_DASH}sigsig{_DASH}matanga",
    "Autopista Cuenca – Azogues": rf"autopista cuenca{_DASH}azogues",
    "Cumbe – La Jarata – Oña": rf"cumbe{_DASH}la jarata{_DASH}ona",
    "Cuenca – Cañar – Alausí": rf"cuenca{_DASH}canar{_DASH}alausi",
    "Zhud – Cochancay – El Triunfo": rf"zhud{_DASH}cochancay{_DASH}el triunfo",
}
_ROAD = re.compile("|".join(f"({pattern})" for pattern in ROADS.values()))

# "Así están las vías de Azuay", "Se cierra la vía Cuenca-Molleturo".
_HEADLINE = re.compile(r"\b(vias?|carreteras?)\b")
_HEADLINE_STATE = re.compile(
    r"\b(cerrad[oa]s?|cierran?|cerro|habilitad[oa]s?|habilitan?|reabren?|asi estan|estado|"
    r"deslizamientos?|derrumbes?)\b"
)
_CLOSED = re.compile(
    r"\b(cerrad[oa]s?|se cerro|se cierra|se suspendera|no (hay|habia) paso|sin paso|cierre total)\b"
)
_PARTIAL = re.compile(
    r"\b(parcial(mente)?|un (solo )?carril|paso (es )?controlado|por turnos|restriccion(es)?|"
    r"intermitente)\b"
)
_OPEN = re.compile(r"\b(habilitad[oa]s?|se reabrio|transito normal)\b")
# The report changes subject: what follows is about other roads.
_NEW_SUBJECT = re.compile(
    r"\bvias (habilitadas|parcialmente|cerradas|con|del)\b|\bmas noticias\b|\ble puede interesar\b"
)
# "Los conductores deben tomar la Zhud-Cochancay": the way around, not the closed one.
_WAY_AROUND = re.compile(
    r"\b(alternas?|alternativas?|(deben|tienen que) (tomar|usar)|"
    r"utilizar(on)?|utilicen)\b"
)
_PLACE = re.compile(r"\b(km|kilometros?|sector)\b")
_SENTENCE_END = re.compile(r"\.(?=\s|$)")
_MAX_DETAIL = 170

CLOSED, PARTIAL, OPEN = "cerrada", "parcial", "habilitada"


@dataclass(frozen=True)
class RoadState:
    road: str
    state: str
    detail: str


def _aligned(text: str) -> str:
    """In lower case and without accents, with every letter in the same place."""
    return "".join((strip_accents(c) or c)[:1] for c in text.lower())


def _state(flat: str) -> str | None:
    closed, partial, is_open = (p.search(flat) for p in (_CLOSED, _PARTIAL, _OPEN))
    if closed:
        # "No había paso. Desde las 08:00 está habilitada": it opened again, but carefully.
        reopened = is_open and is_open.start() > closed.start()
        return PARTIAL if reopened or partial and partial.start() < closed.start() else CLOSED
    if partial:
        return PARTIAL
    return OPEN if is_open else None


def _sentences(text: str) -> Iterator[str]:
    start = 0
    for end in _SENTENCE_END.finditer(text):
        yield text[start : end.start()]
        start = end.end()
    yield text[start:]


def _detail(after: str) -> str:
    """The sentence that says where ("el paso es parcial en el sector Javín"), if it is short."""
    for sentence in list(_sentences(after))[:2]:
        detail = sentence.strip(" :,;.")
        if _PLACE.search(_aligned(detail)) and len(detail) <= _MAX_DETAIL:
            return f"{detail[:1].upper()}{detail[1:]}."
    return ""


def read_states(body: str, title: str = "") -> list[RoadState]:
    """What an article says of each highway, the open ones included. If it names one several
    times, the first that says how it is counts: the headline, if it says it."""
    body = f"{title}. {body}"
    body = re.sub(r"\(adsbygoogle.*?\}\);", " ", body)
    flat = _aligned(body)
    names = list(ROADS)
    mentions = [(m.start(), m.end(), names[m.lastindex - 1]) for m in _ROAD.finditer(flat)]
    states: dict[str, str] = {}
    details: dict[str, str] = {}
    for i, (start, end, road) in enumerate(mentions):
        limit = mentions[i + 1][0] if i + 1 < len(mentions) else len(flat)
        if other := _NEW_SUBJECT.search(flat, end, limit):
            limit = other.start()
        previous_end = max((m.end() for m in _SENTENCE_END.finditer(flat, 0, start)), default=0)
        if _WAY_AROUND.search(flat, previous_end, start):
            continue
        # What is said after the name; failing that, at the start of its sentence.
        state = _state(flat[end:limit]) or _state(flat[previous_end:start])
        if state:
            states.setdefault(road, state)
        # The headline tells that it is closed; where, the body.
        if start > len(title) and (detail := _detail(body[end:limit])):
            details.setdefault(road, detail)
    return [RoadState(road, state, details.get(road, "")) for road, state in states.items()]


def is_road_report(title: str) -> bool:
    headline = strip_accents(title.lower())
    return bool(_HEADLINE.search(headline) and _HEADLINE_STATE.search(headline))


class RoadReportReader:
    """Reads the articles of today and yesterday into the file of highways."""

    def __init__(
        self,
        download: network.Downloader = network.download,
        today: Callable[[], date] = date.today,
    ) -> None:
        self._download = download
        self._today = today

    def read(self) -> dict[str, Any]:
        start = self._today() - timedelta(days=_DAYS)
        articles = {}
        for words in SEARCHES:
            for article in el_mercurio.read_articles(
                self._download(el_mercurio.search_url(start, words))
            ):
                if is_road_report(article.title):
                    articles[article.link] = article
        # Newest first: of each highway, the latest article that says how it is counts.
        latest = sorted(articles.values(), key=lambda a: (a.moment, a.link or ""), reverse=True)
        seen: set[str] = set()
        roads = []
        for article in latest:
            for found in read_states(article.body, article.title):
                if found.road in seen:
                    continue
                seen.add(found.road)
                if found.state != OPEN:
                    roads.append(self._entry(found, article))
        roads.sort(key=lambda road: (road["estado"] != CLOSED, road["via"]))
        return {
            "metadata": {
                "titulo": "Carreteras cerradas o con paso parcial para salir de Cuenca",
                "fuente": "El Mercurio (Cuenca), con el reporte vial del ECU 911",
                "pagina": el_mercurio.CUENCA_PAGE,
                "nota": "Solo las que no están habilitadas del todo, según las notas de hoy y de "
                "ayer. Se lee automáticamente: puede faltar alguna. Vale el día de su fecha.",
            },
            "vias": roads,
        }

    @staticmethod
    def _entry(found: RoadState, article: el_mercurio.Article) -> dict[str, Any]:
        cites_report = "ecu 911" in article.body.lower().replace("ecu911", "ecu 911")
        return {
            "via": found.road,
            "estado": found.state,
            "detalle": found.detail,
            "fecha": article.published,
            "fuente": {
                "nombre": "El Mercurio, con el reporte del ECU 911"
                if cites_report
                else "El Mercurio",
                "url": article.link,
            },
        }
