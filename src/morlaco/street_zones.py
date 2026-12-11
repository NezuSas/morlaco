"""Which garbage zones each street goes through, for the page that answers by street.

A street may go through several zones, with different days: the page then asks for the nearest
cross street. To be safe, a street that runs along the border of two zones counts in both, and
the thin gaps between two zones belong to the zones next to them.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from collections.abc import Iterator
from typing import Any

# The zone of a stretch that is in none of them.
OUTSIDE = 0

_METRES_PER_DEGREE = 111_200
# A point of the street every so many metres, and how far to its sides we look for zones.
_STEP = 12
_SIDE = 20
# A zone counts if the street runs through it for this long, or for this part of its length.
_MIN_METRES = 40
_MIN_PART = 0.25
_UNNAMED = {"s/n", "sn", "no tiene nombre", "sin nombre"}

Point = tuple[float, float]


class ZoneMap:
    """Tells the garbage zones near a point."""

    # Degrees of latitude of each strip: only the sides of its strip are checked for a point.
    _STRIP = 0.0005

    def __init__(self, zones: list[dict[str, Any]]) -> None:
        self._zones = [
            (zone["properties"]["zona"], self._strips(zone["geometry"])) for zone in zones
        ]

    @classmethod
    def _strips(cls, geometry: dict[str, Any]) -> dict[int, list[tuple[Point, Point]]]:
        polygons = geometry["coordinates"]
        if geometry["type"] == "Polygon":
            polygons = [polygons]
        strips = defaultdict(list)
        for ring in (ring for polygon in polygons for ring in polygon):
            for begin, end in zip(ring, ring[1:], strict=False):
                low, high = sorted((begin[1], end[1]))
                for strip in range(math.floor(low / cls._STRIP), math.floor(high / cls._STRIP) + 1):
                    strips[strip].append((begin, end))
        return dict(strips)

    def near(self, point: Point) -> set[int]:
        """The zones at the point or a few metres to its sides; OUTSIDE if there are none."""
        x, y = point
        side = _SIDE / _METRES_PER_DEGREE
        around = ((x, y), (x - side, y), (x + side, y), (x, y - side), (x, y + side))
        return {
            number for number, strips in self._zones if any(self._inside(p, strips) for p in around)
        } or {OUTSIDE}

    @classmethod
    def _inside(cls, point: Point, strips: dict[int, list[tuple[Point, Point]]]) -> bool:
        x, y = point
        inside = False
        for (x1, y1), (x2, y2) in strips.get(math.floor(y / cls._STRIP), ()):
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                inside = not inside
        return inside


class StreetZones:
    """The zones of every street and, if it goes through several, those of each cross street."""

    def __init__(self, streets: list[dict[str, Any]], zones: list[dict[str, Any]]) -> None:
        self._streets = [
            street
            for street in streets
            if street["properties"]["nombre"].lower().strip() not in _UNNAMED
        ]
        self._map = ZoneMap(zones)
        self._points = [list(self._sample(street)) for street in self._streets]
        self._cells = defaultdict(set)
        for index, points in enumerate(self._points):
            for point in points:
                self._cells[self._cell(point)].add(index)

    def build(self) -> list[dict[str, Any]]:
        """One entry per street: name (n), other names (o), zones (z) and cross streets (c)."""
        return sorted(map(self._entry, range(len(self._streets))), key=lambda entry: entry["n"])

    def _entry(self, index: int) -> dict[str, Any]:
        properties = self._streets[index]["properties"]
        near = [self._map.near(point) for point in self._points[index]]
        zones = self._main_zones(near)
        entry = {"n": properties["nombre"], "z": zones}
        if properties.get("otros_nombres"):
            entry["o"] = properties["otros_nombres"]
        if len(zones) > 1:
            entry["c"] = self._crossings(index, near, set(zones))
        return entry

    @staticmethod
    def _main_zones(near: list[set[int]]) -> list[int]:
        count = defaultdict(int)
        for zones in near:
            for zone in zones:
                count[zone] += 1
        enough = min(_MIN_METRES / _STEP, _MIN_PART * len(near))
        return sorted(zone for zone, points in count.items() if points >= enough)

    def _crossings(
        self, index: int, near: list[set[int]], allowed: set[int]
    ) -> dict[str, list[int]]:
        found = defaultdict(set)
        for point, zones in zip(self._points[index], near, strict=False):
            column, row = self._cell(point)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for other in self._cells.get((column + dx, row + dy), ()):
                        if other != index:
                            found[self._streets[other]["properties"]["nombre"]] |= zones & allowed
        return {name: sorted(zones) for name, zones in sorted(found.items()) if zones}

    @staticmethod
    def _cell(point: Point) -> tuple[int, int]:
        size = _STEP / _METRES_PER_DEGREE
        return math.floor(point[0] / size), math.floor(point[1] / size)

    @staticmethod
    def _sample(street: dict[str, Any]) -> Iterator[Point]:
        for line in street["geometry"]["coordinates"]:
            for (x1, y1), (x2, y2) in zip(line, line[1:], strict=False):
                metres = math.hypot(x2 - x1, y2 - y1) * _METRES_PER_DEGREE
                steps = max(1, math.ceil(metres / _STEP))
                for i in range(steps):
                    yield x1 + (x2 - x1) * i / steps, y1 + (y2 - y1) * i / steps
            yield tuple(line[-1][:2])


def street_zones_json(
    streets: list[dict[str, Any]], zones: list[dict[str, Any]], rural: dict[str, str]
) -> str:
    """The file of the page: the zones, what EMAC does outside them, and one street per line."""
    schedules = [
        {key: zone["properties"][key] for key in _ZONE_KEYS if key in zone["properties"]}
        for zone in sorted(zones, key=lambda zone: zone["properties"]["zona"])
    ]
    compact = {"ensure_ascii": False, "separators": (",", ":")}
    lines = ",\n".join(
        json.dumps(entry, **compact) for entry in StreetZones(streets, zones).build()
    )
    return (
        f'{{"zonas":{json.dumps(schedules, **compact)},\n'
        f'"rural":{json.dumps(rural, **compact)},\n"calles":[\n{lines}\n]}}\n'
    )


_ZONE_KEYS = ("zona", "dias", "dias_iso", "desde", "hasta", "dia_reciclaje")
