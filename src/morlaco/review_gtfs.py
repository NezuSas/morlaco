"""Checks on the published GTFS feed, for the daily review.

Two levels. `problems` checks in Python what breaks most often when the portal's or the IDE's
data changes: that the files are there and every reference points to something that exists,
that no route, trip or shape is empty, that the order and distances of the stops advance, that
the stops fall in Cuenca and that the feed is not about to expire. `validator_notices` reads
the report of MobilityData's official validator, which the workflow runs with Java before the
review and which covers every rule of the specification.
"""

from __future__ import annotations

import csv
import io
import json
import zipfile
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from datetime import date, datetime, timedelta
from typing import Any

FILES = (
    "agency.txt",
    "routes.txt",
    "trips.txt",
    "stops.txt",
    "stop_times.txt",
    "frequencies.txt",
    "shapes.txt",
    "calendar.txt",
    "feed_info.txt",
)
UNIQUE_IDS = (
    ("agency.txt", "agency_id"),
    ("routes.txt", "route_id"),
    ("trips.txt", "trip_id"),
    ("stops.txt", "stop_id"),
    ("calendar.txt", "service_id"),
)
# (file, field, file where that identifier must exist)
REFERENCES = (
    ("routes.txt", "agency_id", "agency.txt"),
    ("trips.txt", "route_id", "routes.txt"),
    ("trips.txt", "service_id", "calendar.txt"),
    ("trips.txt", "shape_id", "shapes.txt"),
    ("stop_times.txt", "trip_id", "trips.txt"),
    ("stop_times.txt", "stop_id", "stops.txt"),
    ("frequencies.txt", "trip_id", "trips.txt"),
)
# A loose rectangle around the Cuenca canton.
LATITUDE = (-3.35, -2.5)
LONGITUDE = (-79.65, -78.7)
VALIDITY_DAYS = 60  # warn if the feed expires in less than this
EXAMPLES = 3
RULES = "https://gtfs-validator.mobilitydata.org/rules.html"
SEVERITY = {"ERROR": "error", "WARNING": "aviso"}  # INFO ones are not listed
# What best identifies a case in the report's samples, in this order.
_SAMPLE_KEYS = (
    "filename",
    "childFilename",
    "fieldName",
    "childFieldName",
    "fieldValue",
    "routeId",
    "tripId",
    "stopId",
    "shapeId",
    "csvRowNumber",
)

Row = dict[str, str]
Tables = dict[str, list[Row]]


def _tables(content: bytes) -> Tables:
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        return {
            name: list(csv.DictReader(io.StringIO(z.read(name).decode("utf-8-sig"))))
            for name in z.namelist()
            if name.endswith(".txt")
        }


def _sentence(problem: str, cases: Iterable[str]) -> str:
    """The problem and a few of its cases, for a person to read."""
    unique = list(dict.fromkeys(cases))
    sample = ", ".join(unique[:EXAMPLES])
    rest = f" y {len(unique) - EXAMPLES} más" if len(unique) > EXAMPLES else ""
    return f"{problem}: {sample}{rest}."


def _number(text: str | None) -> float | None:
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def _seconds(clock: str) -> int | None:
    try:
        h, m, s = (int(x) for x in clock.split(":"))
    except (AttributeError, ValueError):
        return None
    return h * 3600 + m * 60 + s


def _repeated_ids(rows: list[Row], field_name: str) -> list[str]:
    return [k for k, n in Counter(f.get(field_name, "") for f in rows).items() if n > 1]


def _advances(rows: list[Row]) -> bool:
    """Whether the times and distances of a trip's stops move forward."""
    times = [_seconds(row["arrival_time"]) for row in rows]
    meters = [_number(row.get("shape_dist_traveled", "")) for row in rows]
    if None in times or None in meters:
        return False
    return all(a <= b for a, b in zip(times, times[1:], strict=False)) and all(
        a < b for a, b in zip(meters, meters[1:], strict=False)
    )


def _in_cuenca(stop: Row) -> bool:
    lat, lon = _number(stop.get("stop_lat", "")), _number(stop.get("stop_lon", ""))
    return (
        lat is not None
        and lon is not None
        and LATITUDE[0] <= lat <= LATITUDE[1]
        and LONGITUDE[0] <= lon <= LONGITUDE[1]
    )


def _is_possible_frequency(row: Row) -> bool:
    begin, end = _seconds(row["start_time"]), _seconds(row["end_time"])
    interval = _number(row["headway_secs"])
    return begin is not None and end is not None and end > begin and bool(interval) and interval > 0


class GtfsReviewer:
    """Looks for problems in the tables of a feed. Each check yields sentences for a person."""

    def __init__(self, tables: Tables, today: date) -> None:
        self._tables = tables
        self._today = today

    def problems(self) -> list[str]:
        if missing := list(self._missing_files()):
            return missing
        checks = (
            self._empty_files,
            self._repeated_ids,
            self._broken_references,
            self._routes_without_trips,
            self._unused_stops,
            self._trips_without_frequency,
            self._trip_stops,
            self._shapes,
            self._stops_outside_cuenca,
            self._impossible_frequencies,
            self._validity,
        )
        return [problem for check in checks for problem in check()]

    def _ids(self, file: str, field_name: str) -> set[str]:
        return {row[field_name] for row in self._tables[file]}

    def _missing_files(self) -> Iterator[str]:
        if missing := [file for file in FILES if file not in self._tables]:
            yield _sentence("Faltan archivos en el feed", missing)

    def _empty_files(self) -> Iterator[str]:
        if empty := [file for file in FILES if not self._tables[file]]:
            yield _sentence("Archivos del feed sin filas", empty)

    def _repeated_ids(self) -> Iterator[str]:
        for file, field_name in UNIQUE_IDS:
            if repeated := _repeated_ids(self._tables[file], field_name):
                yield _sentence(f"`{field_name}` repetido en {file}", repeated)

    def _broken_references(self) -> Iterator[str]:
        for file, field_name, target in REFERENCES:
            valid = self._ids(target, field_name)
            values = [row.get(field_name, "") for row in self._tables[file]]
            if broken := [value for value in values if value not in valid]:
                yield _sentence(f"{file} usa un `{field_name}` que no existe", broken)

    def _routes_without_trips(self) -> Iterator[str]:
        if unused := self._ids("routes.txt", "route_id") - self._ids("trips.txt", "route_id"):
            yield _sentence("Rutas sin viajes", sorted(unused))

    def _unused_stops(self) -> Iterator[str]:
        if unused := self._ids("stops.txt", "stop_id") - self._ids("stop_times.txt", "stop_id"):
            yield _sentence("Paradas que ningún viaje usa", sorted(unused))

    def _trips_without_frequency(self) -> Iterator[str]:
        trips = self._ids("trips.txt", "trip_id")
        if without := trips - self._ids("frequencies.txt", "trip_id"):
            yield _sentence("Viajes sin frecuencia", sorted(without))

    def _trip_stops(self) -> Iterator[str]:
        """Each trip has at least two stops, in order, with time and distance moving forward."""
        by_trip: dict[str, list[Row]] = defaultdict(list)
        for row in self._tables["stop_times.txt"]:
            by_trip[row["trip_id"]].append(row)
        short, going_back = [], []
        for trip in sorted(self._ids("trips.txt", "trip_id")):
            rows = sorted(by_trip.get(trip, []), key=lambda r: _number(r["stop_sequence"]) or 0)
            if len(rows) < 2:
                short.append(trip)
            elif not _advances(rows):
                going_back.append(trip)
        if short:
            yield _sentence("Viajes con menos de dos paradas", short)
        if going_back:
            yield _sentence("Viajes cuya hora o distancia retrocede entre paradas", going_back)

    def _shapes(self) -> Iterator[str]:
        """Each shape has at least two points and a distance that does not go back."""
        points: dict[str, list[tuple[float, float]]] = defaultdict(list)
        for row in self._tables["shapes.txt"]:
            sequence = _number(row["shape_pt_sequence"]) or 0
            points[row["shape_id"]].append((sequence, _number(row.get("shape_dist_traveled")) or 0))
        bad = []
        for shape, unsorted_points in sorted(points.items()):
            distances = [meters for _, meters in sorted(unsorted_points)]
            goes_back = any(b < a for a, b in zip(distances, distances[1:], strict=False))
            if len(distances) < 2 or goes_back:
                bad.append(shape)
        if bad:
            yield _sentence("Recorridos con menos de dos puntos o distancia que retrocede", bad)

    def _stops_outside_cuenca(self) -> Iterator[str]:
        stops = self._tables["stops.txt"]
        if outside := [stop["stop_id"] for stop in stops if not _in_cuenca(stop)]:
            yield _sentence("Paradas fuera de Cuenca o sin coordenadas", outside)

    def _impossible_frequencies(self) -> Iterator[str]:
        rows = self._tables["frequencies.txt"]
        if bad := [row["trip_id"] for row in rows if not _is_possible_frequency(row)]:
            yield _sentence("Frecuencias con horas o intervalo imposibles", bad)

    def _validity(self) -> Iterator[str]:
        """Apps discard expired feeds."""
        ends = []
        for row in self._tables["calendar.txt"]:
            try:
                ends.append(datetime.strptime(row["end_date"], "%Y%m%d").date())
            except ValueError:
                yield f"El servicio `{row['service_id']}` tiene una fecha de fin ilegible."
        if ends and (end := min(ends)) - self._today <= timedelta(days=VALIDITY_DAYS):
            verb = "venció" if end < self._today else "vence"
            yield (
                f"El calendario del feed {verb} el {end.isoformat()}: alarga `END` en "
                "`src/morlaco/gtfs.py`."
            )


def problems(content: bytes, today: date) -> list[str]:
    """The feed's problems, in sentences for a person. Empty if all is well."""
    try:
        tables = _tables(content)
    except (zipfile.BadZipFile, UnicodeDecodeError, csv.Error) as error:
        return [f"El ZIP del feed no se puede leer ({error})."]
    return GtfsReviewer(tables, today).problems()


# ---------- The official validator ----------


def _sample(case: dict[str, Any]) -> str:
    parts = [f"{k}={case[k]}" for k in _SAMPLE_KEYS if k in case]
    return ", ".join(parts[:3])


def _validator_sentence(notice: dict[str, Any]) -> str | None:
    severity = SEVERITY.get(notice.get("severity", ""))
    if not severity:
        return None
    code = notice.get("code", "desconocido")
    total = notice.get("totalNotices", 0)
    samples = notice.get("sampleNotices") or []
    sample = _sample(samples[0]) if samples else ""
    example = f"; por ejemplo, {sample}" if sample else ""
    times = "1 caso" if total == 1 else f"{total} casos"
    return (
        f"El validador oficial da un {severity} `{code}` ({times}{example}). "
        f"Qué significa: {RULES}#{code}-rule"
    )


def _internal_errors(system_errors: bytes | None) -> list[str]:
    if not system_errors:
        return []
    try:
        failures = json.loads(system_errors).get("notices", [])
    except (ValueError, AttributeError):
        return []
    if not failures:
        return []
    codes = ", ".join(sorted({f.get("code", "desconocido") for f in failures}))
    return [f"El validador oficial tuvo errores internos: {codes}."]


def validator_notices(report: bytes | None, system_errors: bytes | None = None) -> list[str]:
    """The errors and warnings in the official validator's report (report.json), in sentences.

    Without a report, the validator never ran (the download or Java failed)."""
    if report is None:
        return [
            "El validador oficial de MobilityData no se pudo ejecutar: revisa el paso "
            "«Validar el GTFS» del workflow."
        ]
    try:
        notices = json.loads(report).get("notices", [])
    except (ValueError, AttributeError):
        return ["El informe del validador oficial no se puede leer."]
    # Errors first.
    notices = sorted(notices, key=lambda n: (n.get("severity") != "ERROR", n.get("code", "")))
    sentences = [sentence for n in notices if (sentence := _validator_sentence(n))]
    return sentences + _internal_errors(system_errors)
