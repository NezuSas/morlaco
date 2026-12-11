"""Where each on-duty pharmacy is.

ARCSA writes addresses its own way ("Av. España Terminal Terrestre y Sebastián de Benalcázar",
"Turuhaico y Enrique Espín") and the app cannot place some, so the nearest one could stay hidden.
Here each is placed at its street corner or, failing that, where OpenStreetMap has the only
pharmacy with that name on that street. The rest stay without a place: nothing is guessed.
"""

from __future__ import annotations

import difflib
import functools
import math
import re
from collections.abc import Iterator
from typing import Any

from morlaco.common import strip_accents
from morlaco.output import DataReader
from morlaco.sources.nearby import (
    _MAX_CORNER_GAP_M,
    Features,
    Point,
    _approaches,
    _point_on_segment,
    _segments,
    _to_meters,
    _words,
)

_AND = re.compile(r"(?i)\s+(?:y|e)\s+")
# "Sucre 4-65", "L-4"; not "24 de Mayo", which is the name of the street.
_HOUSE_NUMBER = re.compile(r"(?i)\b[a-z]?-?\d[\d-]*\b(?!\s+de\b)")
_TYPO = 0.84  # how alike two long words must be to be the same one with a typo
_LONG_WORD = 7
_ON_STREET_M = 60
_SWAPPED_WORD = 5  # letters a word needs to be another one with its letters swapped
# As ARCSA writes it, and as OpenStreetMap does.
_WRITTEN = {
    "pte": "presidente", "gral": "general", "crnel": "coronel", "dr": "doctor",
    "tres": "3", "cinco": "5", "nueve": "9", "diez": "10", "doce": "12",
}  # fmt: skip
_NOT_A_NAME = {"farmacia", "farmacias", "botica", "cuenca", "de", "la", "el", "los", "las"}
#: A street found in an address, and how many of its words the address has.
Match = tuple[int, dict[str, Any]]


class PharmacyPlaces:
    """Adds `lat` and `lon` to the pharmacies on duty it can place."""

    FILE = "farmacias/turnos.json"

    def __init__(self, reader: DataReader) -> None:
        self._reader = reader

    def guard(self, data: dict[str, Any]) -> dict[str, Any]:
        """The shifts with the place of each pharmacy."""
        finder = PlaceFinder(
            self._reader.find_json("calles/calles.geojson").get("features", []),
            self._reader.find_json("ciudad/farmacias.json").get("farmacias", []),
        )
        shifts = [
            {**shift, "farmacias": [self._placed(p, finder) for p in shift["farmacias"]]}
            for shift in data["turnos"]
        ]
        return {**data, "turnos": shifts}

    @staticmethod
    def _placed(pharmacy: dict[str, Any], finder: PlaceFinder) -> dict[str, Any]:
        place = finder.find(pharmacy["nombre"], pharmacy["direccion"])
        if place is None:
            return pharmacy
        lon, lat = place
        return {**pharmacy, "lat": round(lat, 5), "lon": round(lon, 5)}


class PlaceFinder:
    """Finds an address among the streets and the pharmacies of OpenStreetMap."""

    def __init__(self, streets: Features, pharmacies: list[dict[str, Any]]) -> None:
        self._streets = [(street, list(_names(street))) for street in streets]
        self._pharmacies = pharmacies

    def find(self, name: str, address: str) -> Point | None:
        """(lon, lat), or None if there is no telling."""
        return self._corner(address) or self._shop(name, address)

    def _corner(self, address: str) -> Point | None:
        parts = _AND.split(address)
        if len(parts) == 1:  # "Emilio López Ortega 3 Abelardo J Andrade": the number parts them
            parts = [part for part in _HOUSE_NUMBER.split(address) if part.strip()]
        if len(parts) != 2:
            return None
        best: tuple[int, float, Point] | None = None
        for hits_a, a in self._matches(parts[0]):
            for hits_b, b in self._matches(parts[1]):
                hits = hits_a + hits_b
                if a is b or (best and hits < -best[0]):
                    continue
                meters, point = min(_approaches(a, b), default=(math.inf, (0.0, 0.0)))
                if meters <= _MAX_CORNER_GAP_M and (best is None or (-hits, meters) < best[:2]):
                    best = (-hits, meters, point)
        return best[2] if best else None

    def _shop(self, name: str, address: str) -> Point | None:
        """The only pharmacy with that name, or with the brand of the branch ("Medicity" for
        "Medicity Luis de León"), next to a street of the address."""
        wanted = _name_words(name)
        streets = [street for hits, street in self._matches(address) if hits > 1]
        found = [
            (shop["lon"], shop["lat"])
            for shop in self._pharmacies
            if wanted
            and (shop_words := _name_words(shop["nombre"] or ""))
            and shop_words <= wanted
            and any(_is_on(street, (shop["lon"], shop["lat"])) for street in streets)
        ]
        return found[0] if len(found) == 1 else None

    def _matches(self, text: str) -> list[Match]:
        """The streets an address names: all the words of the street are in it, or all those of
        the address are in the street."""
        wanted = _street_words(_HOUSE_NUMBER.sub(" ", text))
        if not wanted:
            return []
        matches = []
        for street, names in self._streets:
            hits = max((_hits(wanted, name) for name in names), default=0)
            if hits:
                matches.append((hits, street))
        return matches


def _names(street: dict[str, Any]) -> Iterator[list[str]]:
    properties = street["properties"]
    for name in [properties["nombre"], *properties.get("otros_nombres", [])]:
        if words := _street_words(name):
            yield words


def _street_words(text: str) -> list[str]:
    return [_WRITTEN.get(word, word) for word in _words(text)]


def _hits(wanted: list[str], street: list[str]) -> int:
    whole = [s for s in street if any(_is_same(w, s) for w in wanted)]
    if not whole:
        return 0
    # "Aurelio Aguilar V." is "Aurelio Aguilar Vásquez"; an initial alone says nothing.
    initials = [s for s in street if s not in whole and any(_is_initial(s, w) for w in wanted)]
    common = len(whole) + len(initials)
    return common if common in (len(street), len(wanted)) else 0


def _is_initial(letter: str, word: str) -> bool:
    return len(letter) == 1 and letter.isalpha() and word.startswith(letter)


@functools.cache
def _is_same(a: str, b: str) -> bool:
    if a == b:
        return True
    if len(a) >= _SWAPPED_WORD and sorted(a) == sorted(b):  # "Johan" and "Jhoan"
        return True
    if min(len(a), len(b)) < _LONG_WORD:
        return False
    return difflib.SequenceMatcher(None, a, b).ratio() >= _TYPO


def _name_words(name: str) -> set[str]:
    words = re.findall("[a-z]+", strip_accents(name.lower()))
    return {w for w in words if w not in _NOT_A_NAME}


def _is_on(street: dict[str, Any], point: Point) -> bool:
    p = _to_meters(point)
    for a, b in _segments(street["geometry"]):
        near = _point_on_segment(p, _to_meters(a), _to_meters(b))
        if math.hypot(p[0] - near[0], p[1] - near[1]) <= _ON_STREET_M:
            return True
    return False
