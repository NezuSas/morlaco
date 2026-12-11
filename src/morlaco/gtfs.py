"""GTFS feed of Cuenca's urban buses, built from the city's data.

GTFS is the standard public transport schedule format used by transit apps. This is a
frequency-based feed ("every 9 minutes from 05:50 to 21:15"), because that is what the city
publishes: there are no exact times per stop.

How it is put together, with what there is:

- Routes, directions, schedules and frequencies: the portal's routes CSV (2025).
- Path (shapes.txt): the portal's routes shapefile (September 2022).
- Stops: the terminals of each path plus the stops registered by the city within 25 m of the
  path, in order.
- Times between stops: estimated at an average speed of 15 km/h, because the city does not
  publish travel times.

The tram, the feeder lines and the line extensions have no schedule in the CSV, so they are
not in the feed.
"""

from __future__ import annotations

import csv
import hashlib
import io
import math
import re
import zipfile
from typing import Any, NamedTuple

from morlaco.common import clean, proper_name, strip_accents

PAGE = "https://nezusas.github.io/morlaco/web/"
REPORTS = "https://github.com/NezuSas/morlaco/issues/new/choose"
AGENCY_URL = "https://www.emov.gob.ec/"
TIME_ZONE = "America/Guayaquil"
# Validity of the feed. Reviewed every year (apps discard expired feeds).
START = "20260101"
END = "20271231"
SPEED_KMH = 15
STOP_DISTANCE_M = 25
# Closer than this, two consecutive stops of a path are the same one.
MIN_STOP_GAP_M = 60
# A registered stop closer than this to the end of a path is already its terminal.
_TERMINAL_MARGIN_M = 30
# Terminals of the same name closer than this are the same stop.
_SAME_TERMINAL_M = 150
SERVICES = {
    "lunes_viernes": ("LV", (1, 1, 1, 1, 1, 0, 0)),
    "sabados": ("SA", (0, 0, 0, 0, 0, 1, 0)),
    "domingos": ("DO", (0, 0, 0, 0, 0, 0, 1)),
}
COMPANY_ACRONYMS = {"SIT"}
# The header of each file of the feed.
HEADERS = {
    "agency.txt": "agency_id agency_name agency_url agency_timezone agency_lang",
    "routes.txt": "route_id agency_id route_short_name route_long_name route_type route_url",
    "trips.txt": "route_id service_id trip_id trip_headsign direction_id shape_id",
    "stops.txt": "stop_id stop_name stop_lat stop_lon",
    "stop_times.txt": "trip_id arrival_time departure_time stop_id stop_sequence "
    "shape_dist_traveled",
    "frequencies.txt": "trip_id start_time end_time headway_secs exact_times",
    "shapes.txt": "shape_id shape_pt_lat shape_pt_lon shape_pt_sequence shape_dist_traveled",
    "calendar.txt": "service_id monday tuesday wednesday thursday friday saturday sunday "
    "start_date end_date",
    "feed_info.txt": "feed_publisher_name feed_publisher_url feed_lang feed_start_date "
    "feed_end_date feed_version feed_contact_url",
}
_OPPOSITE = {"ida": "retorno", "retorno": "ida"}
_METERS_PER_DEGREE = 111_320
_CUENCA_COS = math.cos(math.radians(-2.9))


def _to_meters(lon: float, lat: float) -> tuple[float, float]:
    return lon * _METERS_PER_DEGREE * _CUENCA_COS, lat * _METERS_PER_DEGREE


def _distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def cumulative_path(points: list[list[float]]) -> list[float]:
    """Metres travelled up to each point of the line."""
    accumulated = [0.0]
    meters = [_to_meters(lon, lat) for lon, lat in points]
    for previous, current in zip(meters, meters[1:], strict=False):
        accumulated.append(accumulated[-1] + _distance(previous, current))
    return accumulated


def project(
    point: list[float], line: list[list[float]], accumulated: list[float]
) -> tuple[float, float]:
    """(metres from the start of the line, distance to the line) of the closest point."""
    p = _to_meters(*point)
    best = (math.inf, 0.0)
    meters = [_to_meters(lon, lat) for lon, lat in line]
    for i in range(1, len(meters)):
        a, b = meters[i - 1], meters[i]
        dx, dy = b[0] - a[0], b[1] - a[1]
        length_squared = dx * dx + dy * dy
        t = (
            0.0
            if length_squared == 0
            else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length_squared))
        )
        q = (a[0] + t * dx, a[1] + t * dy)
        distance = _distance(p, q)
        if distance < best[0]:
            best = (distance, accumulated[i - 1] + t * (accumulated[i] - accumulated[i - 1]))
    return best[1], best[0]


def gtfs_time(seconds: float) -> str:
    seconds = round(seconds)
    return f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


def _seconds(hhmm: str) -> int:
    hours, minutes = (int(x) for x in hhmm.split(":")[:2])
    return hours * 3600 + minutes * 60


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", strip_accents(text.lower())).strip("-")


def stop_name(location: str) -> str:
    """'CALLE SANGURIMA INTERSECCION LUIS CORDERO' -> 'Calle Sangurima y Luis Cordero'.

    "CALLE AV. REMIGIO CRESPO" stays as "Av. Remigio Crespo". A house number in place of the
    crossing street stays after the street: "12 de Abril 1-17"."""
    text = re.sub(r"\s+INTERSECCI[OÓ]N\s+(?=\d+-\d+$)", " ", clean(location), flags=re.IGNORECASE)
    text = re.sub(r"\s+INTERSECCI[OÓ]N\s+", " y ", text, flags=re.IGNORECASE)
    text = re.sub(r"\bCALLE\s+(?=AV\b|AVENIDA\b)", "", text, flags=re.IGNORECASE)
    # "la Y" is a fork of the road, not the conjunction.
    return re.sub(r"\bla y(?= de\b|$)", "la Y", proper_name(text))


def _similarity(a: str, b: str) -> int:
    """How many words two names share."""
    return len(set(_slug(a).split("-")) & set(_slug(b).split("-")))


def choose_shapes(
    lines: list[dict[str, Any]], routes: list[dict[str, Any]]
) -> dict[tuple[str, str], dict]:
    """The shape of each (line, direction).

    If a line has two shapes with the same direction (it happens with the 11B), the one that
    best matches the missing direction's destination takes that direction."""
    by_line: dict[str, list[dict]] = {}
    for f in lines:
        if f["properties"]["tipo"] == "linea":
            by_line.setdefault(f["properties"]["linea"], []).append(f)
    chosen: dict[tuple[str, str], dict] = {}
    for line, shapes in by_line.items():
        line_routes = [r for r in routes if r["linea"] == line]
        for direction, shape in _shapes_of_line(shapes, line_routes).items():
            chosen[(line, direction)] = shape
    return chosen


def _shapes_of_line(shapes: list[dict], routes: list[dict[str, Any]]) -> dict[str, dict]:
    """The shape of each direction of one line."""
    chosen: dict[str, dict] = {}
    for f in shapes:
        chosen.setdefault(f["properties"]["sentido"], f)
    leftovers = [f for f in shapes if f not in chosen.values()]
    missing = next((s for s in _OPPOSITE if s not in chosen), None)
    if leftovers and missing:
        destination = next((r["destino"] for r in routes if r["sentido"] == missing), "")
        opposite = _OPPOSITE[missing]
        best = max(
            [*leftovers, chosen[opposite]],
            key=lambda f: _similarity(f["properties"]["hacia"], destination),
        )
        if best is chosen[opposite]:
            chosen[opposite] = leftovers[0]
        chosen[missing] = best
    if all(s in chosen for s in _OPPOSITE) and _are_crossed(chosen, routes):
        chosen["ida"], chosen["retorno"] = chosen["retorno"], chosen["ida"]
    return chosen


def _are_crossed(chosen: dict[str, dict], routes: list[dict[str, Any]]) -> bool:
    """Whether the schedule CSV and the shapefile swap the names of the two directions.

    It happens with the 10, 13, 13B and 27. Each schedule belongs with the shape that ends at
    its destination and starts where it originates."""
    rows = {r["sentido"]: r for r in routes}
    toward = {s: chosen[s]["properties"]["hacia"] for s in _OPPOSITE}

    def fit(crossed: bool) -> int:
        total = 0
        for direction, row in rows.items():
            shape = _OPPOSITE[direction] if crossed else direction
            total += _similarity(toward[shape], row.get("destino") or "")
            total += _similarity(toward[_OPPOSITE[shape]], row.get("origen") or "")
        return total

    return fit(crossed=True) > fit(crossed=False)


def _main_line(geometry: dict[str, Any]) -> list[list[float]]:
    if geometry["type"] == "LineString":
        return geometry["coordinates"]
    return max(geometry["coordinates"], key=len)


def company_name(text: str) -> str:
    """'TURISMO BANIOS' -> 'Turismo Baños' (in the data, ñ is written 'NI').

    Known acronyms stay in capitals."""
    if clean(text).upper() in COMPANY_ACRONYMS:
        return clean(text).upper()
    return re.sub(r"Banios\b", "Baños", proper_name(text))


def endpoints(
    line: str, direction: str, row: dict[str, Any], route_shapes: dict[tuple[str, str], dict]
) -> tuple[str, str]:
    """Origin and destination of a direction.

    Some CSV rows lack one of them; it is then taken from the shape: its destination, or the
    destination of the other direction."""

    def toward(s: str) -> str:
        shape = route_shapes.get((line, s))
        return shape["properties"]["hacia"] if shape else ""

    opposite = "retorno" if direction == "ida" else "ida"
    origin = row["origen"] or toward(opposite) or "Inicio"
    destination = row["destino"] or toward(direction) or "Final"
    return origin, destination


def _line_order(line: str) -> tuple[int, str]:
    match = re.match(r"\d+", line)
    return (int(match.group()) if match else 10**6, line)


def _csv(file: str, rows: list[list[Any]]) -> str:
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(HEADERS[file].split())
    writer.writerows(rows)
    return output.getvalue()


class _StopOnPath(NamedTuple):
    """A stop and how far along the path it is."""

    meters: float
    stop_id: str
    row: list[Any]


class GtfsFeedBuilder:
    """Builds one feed from the routes (schedules), the line shapes and the registered stops."""

    def __init__(
        self,
        routes: list[dict[str, Any]],
        lines: list[dict[str, Any]],
        stops: list[dict[str, Any]],
    ) -> None:
        self._routes = routes
        self._registered_stops = stops
        self._line_shapes = choose_shapes(lines, routes)
        self._agencies: dict[str, str] = {}
        self._route_rows: list[list[Any]] = []
        self._trip_rows: list[list[Any]] = []
        self._frequency_rows: list[list[Any]] = []
        self._shape_rows: list[list[Any]] = []
        self._stop_time_rows: list[list[Any]] = []
        self._stops: dict[str, list[Any]] = {}
        self._used_services: set[str] = set()
        self._lines_without_shape: list[str] = []
        for line in sorted({r["linea"] for r in routes}, key=_line_order):
            self._add_line(line)

    def files(self) -> dict[str, str]:
        """The files of the feed (name -> CSV content)."""
        files = {
            "agency.txt": _csv(
                "agency.txt",
                [[k, v, AGENCY_URL, TIME_ZONE, "es"] for k, v in sorted(self._agencies.items())],
            ),
            "routes.txt": _csv("routes.txt", self._route_rows),
            "trips.txt": _csv("trips.txt", self._trip_rows),
            "stops.txt": _csv("stops.txt", [self._stops[k] for k in sorted(self._stops)]),
            "stop_times.txt": _csv("stop_times.txt", self._stop_time_rows),
            "frequencies.txt": _csv("frequencies.txt", self._frequency_rows),
            "shapes.txt": _csv("shapes.txt", self._shape_rows),
            "calendar.txt": _csv("calendar.txt", self._calendar_rows()),
        }
        version = self._version(files)
        files["feed_info.txt"] = _csv(
            "feed_info.txt", [["Morlaco", PAGE, "es", START, END, version, REPORTS]]
        )
        return files

    def summary(self, files: dict[str, str]) -> dict[str, Any]:
        """What the feed has, for estado.json."""
        return {
            "rutas": len(self._route_rows),
            "viajes": len(self._trip_rows),
            "paradas": len(self._stops),
            "paradas_registradas": sum(1 for k in self._stops if k.startswith("P")),
            "sin_trazado": self._lines_without_shape,
            "version": self._version(files),
        }

    @staticmethod
    def _version(files: dict[str, str]) -> str:
        """A fingerprint of the data: every file but feed_info.txt, which carries it."""
        content = "".join(files[name] for name in sorted(files) if name != "feed_info.txt")
        return hashlib.sha256(content.encode()).hexdigest()[:12]

    def _calendar_rows(self) -> list[list[Any]]:
        return [
            [service, *days, START, END]
            for service, days in SERVICES.values()
            if service in self._used_services
        ]

    def _add_line(self, line: str) -> None:
        rows = {r["sentido"]: r for r in self._routes if r["linea"] == line}
        if not any((line, direction) in self._line_shapes for direction in rows):
            self._lines_without_shape.append(line)
            return
        self._add_route(line, rows)
        for direction, row in rows.items():
            self._add_direction(line, direction, row)

    def _add_route(self, line: str, rows: dict[str, dict[str, Any]]) -> None:
        direction = "ida" if "ida" in rows else next(iter(rows))
        outbound = rows[direction]
        origin, destination = endpoints(line, direction, outbound, self._line_shapes)
        company = outbound["compania"]
        agency_id = _slug(company) or "sin-empresa"
        self._agencies[agency_id] = company_name(company) if company else "Sin empresa"
        long_name = f"{proper_name(origin)} - {proper_name(destination)}"
        self._route_rows.append([f"L{line}", agency_id, line, long_name, 3, PAGE])

    def _add_direction(self, line: str, direction: str, row: dict[str, Any]) -> None:
        shape = self._line_shapes.get((line, direction))
        if not shape:
            return
        points = _main_line(shape["geometry"])
        accumulated = cumulative_path(points)
        shape_id = f"L{line}-{direction}"
        self._shape_rows += [
            [shape_id, lat, lon, i, round(meters, 1)]
            for i, ((lon, lat), meters) in enumerate(zip(points, accumulated, strict=True), 1)
        ]
        ends = endpoints(line, direction, row, self._line_shapes)
        path_stops = self._stops_on_path(f"L{line}", points, accumulated, ends)
        for stop in path_stops:
            self._stops.setdefault(stop.stop_id, stop.row)
        for day, (service, _) in SERVICES.items():
            schedule = row["horarios"].get(day) or {}
            if all(schedule.get(key) for key in ("inicio", "fin", "intervalo_min")):
                self._add_trip(line, direction, service, proper_name(ends[1]), schedule, path_stops)

    def _stops_on_path(
        self,
        route_id: str,
        points: list[list[float]],
        accumulated: list[float],
        ends: tuple[str, str],
    ) -> list[_StopOnPath]:
        """Departure terminal, nearby registered stops and arrival terminal, in order."""
        origin, destination = ends
        total = accumulated[-1]
        terminals = [
            self._terminal(route_id, origin, points[0], 0.0),
            self._terminal(route_id, destination, points[-1], total),
        ]
        candidates = [*terminals, *self._registered_on_path(points, accumulated)]
        candidates.sort(key=lambda c: c.meters)
        return self._without_crowding(candidates, {t.stop_id for t in terminals})

    def _terminal(self, route_id: str, name: str, point: list[float], meters: float) -> _StopOnPath:
        """The stop of a terminal.

        One direction's arrival and the other's departure share a stop only if they are close;
        otherwise they are different stops with the same name."""
        lon, lat = point[0], point[1]
        base = f"T-{route_id}-{_slug(name)}"
        for n in range(1, 10):
            stop_id = base if n == 1 else f"{base}-{n}"
            existing = self._stops.get(stop_id)
            if existing is None:
                row = [stop_id, f"Terminal {proper_name(name)}", lat, lon]
                return _StopOnPath(meters, stop_id, row)
            gap = _distance(_to_meters(lon, lat), _to_meters(existing[3], existing[2]))
            if gap < _SAME_TERMINAL_M:
                return _StopOnPath(meters, stop_id, existing)
        raise ValueError(f"Demasiadas terminales distintas llamadas {name!r} en {route_id}")

    def _registered_on_path(
        self, points: list[list[float]], accumulated: list[float]
    ) -> list[_StopOnPath]:
        """The stops registered by the city that are next to the path."""
        last = accumulated[-1] - _TERMINAL_MARGIN_M
        nearby = []
        for stop in self._registered_stops:
            lon, lat = stop["geometry"]["coordinates"]
            meters, distance = project([lon, lat], points, accumulated)
            if distance <= STOP_DISTANCE_M and _TERMINAL_MARGIN_M < meters < last:
                stop_id = f"P{stop['properties']['id']}"
                name = stop_name(stop["properties"]["ubicacion"])
                nearby.append(_StopOnPath(meters, stop_id, [stop_id, name, lat, lon]))
        return nearby

    @staticmethod
    def _without_crowding(candidates: list[_StopOnPath], terminals: set[str]) -> list[_StopOnPath]:
        """Each stop once and with strictly increasing distances (already rounded).

        Two stops closer than MIN_STOP_GAP_M (both sides of a corner) become one: the bus does
        not stop twice within half a block. Terminals always stay."""
        seen: set[str] = set()
        kept: list[_StopOnPath] = []
        for candidate in candidates:
            stop = candidate._replace(meters=round(candidate.meters, 1))
            if stop.stop_id in seen or (kept and stop.meters <= kept[-1].meters):
                continue
            if kept and stop.meters - kept[-1].meters < MIN_STOP_GAP_M:
                if stop.stop_id not in terminals:
                    continue
                if kept[-1].stop_id not in terminals:
                    seen.discard(kept.pop().stop_id)
            seen.add(stop.stop_id)
            kept.append(stop)
        return kept

    def _add_trip(
        self,
        line: str,
        direction: str,
        service: str,
        headsign: str,
        schedule: dict[str, Any],
        path_stops: list[_StopOnPath],
    ) -> None:
        self._used_services.add(service)
        route_id, shape_id = f"L{line}", f"L{line}-{direction}"
        trip_id = f"{shape_id}-{service}"
        direction_id = 0 if direction == "ida" else 1
        self._trip_rows.append([route_id, service, trip_id, headsign, direction_id, shape_id])

        begin, end = _seconds(schedule["inicio"]), _seconds(schedule["fin"])
        if end <= begin:  # it ends after midnight
            end += 24 * 3600
        headway = schedule["intervalo_min"] * 60
        self._frequency_rows.append([trip_id, gtfs_time(begin), gtfs_time(end), headway, 0])

        meters_per_second = SPEED_KMH * 1000 / 3600
        for order, (meters, stop_id, _) in enumerate(path_stops, 1):
            clock = gtfs_time(begin + meters / meters_per_second)
            self._stop_time_rows.append([trip_id, clock, clock, stop_id, order, round(meters, 1)])


def build(
    routes: list[dict[str, Any]], lines: list[dict[str, Any]], stops: list[dict[str, Any]]
) -> tuple[dict[str, str], dict[str, Any]]:
    """The files of the feed (name -> CSV content) and a summary."""
    builder = GtfsFeedBuilder(routes, lines, stops)
    files = builder.files()
    return files, builder.summary(files)


def to_zip(files: dict[str, str]) -> bytes:
    """Packs the feed. The ZIP only changes if the data does: every entry has a fixed date and
    says it was created on Unix (otherwise Windows and GitHub would differ)."""
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as file:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3  # Unix
            file.writestr(info, files[name].encode("utf-8"))
    return output.getvalue()
