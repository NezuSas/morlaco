"""Bus stops that can be told apart, and which ones no line reaches.

The city gives the same name to many stops of a road ("Autopista - Paccha", 16 times): those get
the street or neighbourhood next to them that tells them apart best. And about a hundred are far
from every line it publishes: they come out marked, so nobody is sent there to wait.
"""

from __future__ import annotations

import difflib
import math
from collections import Counter
from collections.abc import Iterable, Iterator
from typing import Any

from morlaco.output import DataReader
from morlaco.sources.nearby import Point, _point_on_segment, _segments, _to_meters, _words

_REPEATED = 3  # two stops with one name are the two sides of the street
_STREET_M = 60
_NEIGHBORHOOD_M = 500
_LINE_M = 40
_CELL_M = 100
_LONG_WORD = 5
_TYPO = 0.8  # how alike two words must be to be the same one written another way


class StopNames:
    """Reviews the stops before they are published."""

    FILE = "buses/paradas.geojson"

    def __init__(self, reader: DataReader) -> None:
        self._reader = reader

    def guard(self, stops: dict[str, Any]) -> dict[str, Any]:
        lines = _Segments(self._features("buses/lineas.geojson"))
        places = _Places(
            _Segments(self._features("calles/calles.geojson")),
            self._reader.find_json("ciudad/barrios.json").get("barrios", []),
        )
        features = stops["features"]
        groups: dict[str, list[int]] = {}
        for index, feature in enumerate(features):
            groups.setdefault(feature["properties"]["nombre"], []).append(index)
        references: dict[int, str] = {}
        for name, members in groups.items():
            if len(members) >= _REPEATED and not name.endswith(")"):
                points = [_point(features[i]) for i in members]
                references.update(zip(members, places.telling_apart(points, name), strict=True))
        return {
            **stops,
            "features": [
                self._stop(feature, lines, references.get(index))
                for index, feature in enumerate(features)
            ],
        }

    def _features(self, path: str) -> list[dict[str, Any]]:
        return self._reader.find_json(path).get("features", [])

    @staticmethod
    def _stop(stop: dict[str, Any], lines: _Segments, reference: str | None) -> dict[str, Any]:
        properties = {k: v for k, v in stop["properties"].items() if k != "sin_linea_cerca"}
        if reference:
            properties["nombre"] = f"{properties['nombre']} ({reference})"
        if lines and lines.nearest(_point(stop), _LINE_M) is None:
            properties["sin_linea_cerca"] = True
        return {**stop, "properties": properties}


def _point(stop: dict[str, Any]) -> Point:
    x, y = stop["geometry"]["coordinates"][:2]
    return (x, y)


class _Segments:
    """Finds which lines pass near a point without measuring the distance to all of them."""

    def __init__(self, features: Iterable[dict[str, Any]]) -> None:
        self._cells: dict[tuple[int, int], list[tuple[Any, Point, Point]]] = {}
        for feature in features:
            for first, second in _segments(feature["geometry"]):
                a, b = _to_meters(first), _to_meters(second)
                for cell in self._crossed(a, b):
                    self._cells.setdefault(cell, []).append((feature, a, b))

    def __bool__(self) -> bool:
        return bool(self._cells)

    def nearest(self, point: Point, meters: float) -> dict[str, Any] | None:
        return next((feature for _, feature in self.near(point, meters)), None)

    def near(self, point: Point, meters: float) -> list[tuple[float, dict[str, Any]]]:
        """Those at most `meters` away (up to a cell), from the nearest."""
        p = _to_meters(point)
        x, y = int(p[0] // _CELL_M), int(p[1] // _CELL_M)
        found = []
        for cell in ((i, j) for i in (x - 1, x, x + 1) for j in (y - 1, y, y + 1)):
            for feature, a, b in self._cells.get(cell, []):
                near = _point_on_segment(p, a, b)
                distance = math.hypot(p[0] - near[0], p[1] - near[1])
                if distance <= meters:
                    found.append((distance, feature))
        return sorted(found, key=lambda f: f[0])

    @staticmethod
    def _crossed(a: Point, b: Point) -> Iterator[tuple[int, int]]:
        xs, ys = sorted((a[0], b[0])), sorted((a[1], b[1]))
        for x in range(int(xs[0] // _CELL_M), int(xs[1] // _CELL_M) + 1):
            for y in range(int(ys[0] // _CELL_M), int(ys[1] // _CELL_M) + 1):
                yield x, y


class _Places:
    """What is next to a point: a street or, failing that, a neighbourhood."""

    def __init__(self, streets: _Segments, neighborhoods: list[dict[str, Any]]) -> None:
        self._streets = streets
        self._neighborhoods = neighborhoods

    def telling_apart(self, points: list[Point], name: str) -> list[str | None]:
        """For each stop of a repeated name, what is next to it; of what is near, what the other
        stops with that name share least, so that they can be told apart."""
        nearby = [self._next_to(point, name) for point in points]
        shared = Counter(place for places in nearby for place in set(places))
        return [
            min(places, key=lambda p: (shared[p], places.index(p)), default=None)
            for places in nearby
        ]

    def _next_to(self, point: Point, name: str) -> list[str]:
        """The streets and then the neighbourhoods near a point, from the nearest, unless the name
        already says them."""
        said = _words(name)
        found: list[str] = []
        for _, street in self._streets.near(point, _STREET_M):
            if not _says(said, street_name := street["properties"]["nombre"]):
                found.append(f"junto a {street_name}")
        x, y = _to_meters(point)
        near = []
        for place in self._neighborhoods:
            px, py = _to_meters((place["lon"], place["lat"]))
            if math.hypot(px - x, py - y) <= _NEIGHBORHOOD_M:
                near.append((math.hypot(px - x, py - y), place["nombre"]))
        found += [f"cerca de {place}" for _, place in sorted(near) if not _says(said, place)]
        return list(dict.fromkeys(found))


def _says(said: list[str], place: str) -> bool:
    """Whether the name already has a word of the place, even written a little differently
    ("Huizhil" and "Huishil")."""
    return any(
        word == other or (min(len(word), len(other)) >= _LONG_WORD and _alike(word, other))
        for word in _words(place)
        for other in said
    )


def _alike(a: str, b: str) -> bool:
    return difflib.SequenceMatcher(None, a, b).ratio() >= _TYPO
