"""Services near your street, from the Cuenca en Datos portal: free WiFi, markets, drop-off
points for used batteries and Guardia Ciudadana posts.

The city's CSV files carry coordinates in several formats and with errors: "-291,509" for
-2.91509, "-2.899.263" for -2.899263, UTM coordinates with thousands separators
("722.710.848") and, for some markets, longitudes that fall outside the city. Whatever can be
recovered is recovered, and whatever does not fall in Cuenca is dropped and counted: showing
no point is better than showing it somewhere else.
"""

from __future__ import annotations

import csv
import io
import json
import math
import re
from collections.abc import Iterator
from typing import Any

from morlaco import geo
from morlaco.common import SourceResult, clean, decode, proper_name, strip_accents
from morlaco.sources.base import Source
from morlaco.sources.open_data_portal import (
    fix_coordinate,
    latest_csv,
    package_metadata,
    package_record,
)

# The urban area and its surroundings: a point outside is misplaced.
BOX = (-79.12, -3.05, -78.90, -2.80)  # west, south, east, north
# The municipal markets are all in the city: a tighter box catches longitudes with a missing
# digit (-79.105738 for -79.0105738).
MARKETS_BOX = (-79.07, -2.95, -78.94, -2.84)
DATASET_CATALOG = {
    "wifi": "76ae0314-b80e-4177-8d02-f130d95fc6a0",
    "mercados": "4cf73282-4aaf-4224-bf78-6712b4598ebe",
    "pilas": "b6bd3be3-aaea-47b2-b746-4eb7ae3caf12",
    "guardia": "30fc3976-acd1-439b-9184-45043eec6c41",
}
_NO_DATA = {"", "ND", "N/D", "S/N", "0"}
# Morlaco's street index, to locate by their corner the places with broken coordinates.
STREETS = "https://nezusas.github.io/morlaco/datos/calles/calles.geojson"
_GENERIC = {"calle", "av", "avenida", "pasaje", "via", "de", "del", "la", "las", "los", "el", "y"}
# Two streets further apart than this do not meet.
_MAX_CORNER_GAP_M = 40
# A corner further than this (degrees) from the source's latitude is another corner.
_MAX_LATITUDE_GAP = 0.004
# Segments that start further apart than this (degrees) cannot cross.
_FAR_SEGMENTS = 0.01

Box = tuple[float, ...]
Point = tuple[float, float]
Segment = tuple[Point, Point]
Features = list[dict[str, Any]]


def _rows(text: str) -> list[dict[str, str]]:
    header = text.splitlines()[0] if text.strip() else ""
    separator = ";" if header.count(";") > header.count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=separator)
    return [{clean(k).lower(): clean(v or "") for k, v in row.items() if k} for row in reader]


def _value(value: str | None) -> str | None:
    value = clean(value or "")
    return None if value.upper() in _NO_DATA else value


def _in_cuenca(lon: float, lat: float, box: Box = BOX) -> bool:
    return box[0] <= lon <= box[2] and box[1] <= lat <= box[3]


def geographic(lat: str, lon: str, box: Box = BOX) -> Point | None:
    """(lon, lat) from two texts in degrees, with or without broken separators; None if it is
    not in Cuenca."""
    for convert in (lambda text, _: float(text.replace(",", ".")), fix_coordinate):
        try:
            point = (convert(lon, 2), convert(lat, 1))
        except (ValueError, TypeError):
            continue
        if _in_cuenca(*point, box):
            return point
    return None


_DAYS = re.compile(
    r"(?i)^(lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo) a (\w+)\s*/?\s*"
)
_DAYS_EN = {
    "lunes": "Monday", "martes": "Tuesday", "miercoles": "Wednesday", "jueves": "Thursday",
    "viernes": "Friday", "sabado": "Saturday", "domingo": "Sunday",
}  # fmt: skip
_ACCENTED_DAYS = {
    "Miercoles": "Miércoles",
    "Sabado": "Sábado",
    "sabado": "sábado",
    "miercoles": "miércoles",
}
_CONNECTION = re.compile(r"(\d+) HORAS CADA (\d+) HORAS")
_HOUR = re.compile(r"(\d{1,2})[H:](\d{2})")


def _hour_range(text: str) -> tuple[str, str]:
    """The hours in Spanish and English ("de 08:00 a 18:00", "08:00 to 18:00"), or two blanks."""
    hours = _HOUR.findall(text)
    if len(hours) < 2:
        return "", ""
    (h1, m1), (h2, m2) = hours[:2]
    start, end = f"{int(h1):02d}:{m1}", f"{int(h2):02d}:{m2}"
    return f"de {start} a {end}", f"{start} to {end}"


def _day_range(text: str) -> tuple[str, str] | None:
    """The days in Spanish and English ("Lunes a viernes", "Monday to Friday")."""
    days = _DAYS.match(text)
    if not days:
        return None
    start, end = (strip_accents(d.lower()) for d in days.groups())
    if start not in _DAYS_EN or end not in _DAYS_EN:
        return None
    es = f"{start.capitalize()} a {days.group(2).lower()}"
    for plain, accented in _ACCENTED_DAYS.items():
        es = es.replace(plain, accented)
    return es, f"{_DAYS_EN[start]} to {_DAYS_EN[end]}"


def schedule(text: str | None) -> dict[str, str] | None:
    """The source's schedule, readable and in both languages: '08H00-18H00' -> '08:00 a 18:00'."""
    text = clean(text or "")
    upper = text.upper()
    if upper in _NO_DATA:
        return None
    if "24/7" in upper:
        return {"es": "Todos los días, las 24 horas", "en": "Every day, 24 hours"}
    if connection := _CONNECTION.search(upper):
        hours, each = connection.groups()
        return {
            "es": f"Conexión de {hours} horas cada {each} horas",
            "en": f"{hours} hours of connection every {each} hours",
        }
    hours_es, hours_en = _hour_range(upper)
    if days := _day_range(text):
        days_es, days_en = days
        return {
            "es": f"{days_es}, {hours_es}".strip(", "),
            "en": f"{days_en}, {hours_en}".strip(", "),
        }
    if hours_es:
        return {"es": hours_es[0].upper() + hours_es[1:], "en": hours_en}
    sentence = text[0].upper() + text[1:].lower()
    return {"es": sentence, "en": sentence}


def _address(text: str | None) -> str | None:
    """The readable address, without the "ND" and "S/N" fillers."""
    # "S7N" and "S00N" are also "S/N", mistyped; "ESQ", a corner already told by the crossing.
    text = re.sub(r"(?i)\b(nd|s[/\d]*n|esq)\b", " ", _value(text) or "")
    # "CRNELVARGAS MACHUCA", "GRALJOSE MARIA": the rank stuck to the name.
    text = re.sub(r"(?i)\b(crnel|gral)(?=[a-z])", r"\1 ", text)
    # "PADRE AGUIRRE AGUIRRE": the source sometimes repeats the last word.
    text = re.sub(r"(?i)\b(\w+)(\s+\1\b)+", r"\1", clean(text))
    return proper_name(text) if text else None


def _utm_number(text: str, integer_digits: int, all_digits: str | None = None) -> float:
    """A UTM coordinate whose decimal point was lost among the thousands separators."""
    digits = re.sub(r"\D", "", text)
    decimals = re.sub(r"\D", "", all_digits) if all_digits is not None else digits
    return float(f"{digits[:integer_digits]}.{decimals[integer_digits:]}")


def from_utm(easting: str, northing: str) -> Point | None:
    """(lon, lat) from UTM 17 South coordinates written with or without thousands separators."""
    try:
        e = _utm_number(easting.split(",")[0], 6, all_digits=easting)
        n = _utm_number(northing, 7)
    except ValueError:
        return None
    if not (600_000 < e < 800_000 and 9_600_000 < n < 9_750_000):
        return None
    lon, lat = geo.utm_to_geographic(e, n)
    return (lon, lat) if _in_cuenca(lon, lat) else None


# ---------- Locating a street corner ----------


def _words(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", strip_accents(text.lower()))
    # "PADRE AGUIRRE AGUIRRE": the source sometimes repeats the last word.
    unique = [w for i, w in enumerate(words) if i == 0 or w != words[i - 1]]
    return [w for w in unique if w not in _GENERIC]


def _segments(geometry: dict[str, Any]) -> list[Segment]:
    lines = geometry["coordinates"]
    if geometry["type"] != "MultiLineString":
        lines = [lines]
    return [(a, b) for line in lines for a, b in zip(line, line[1:], strict=False)]


def _to_meters(p: Point) -> Point:
    return (p[0] * 111_320 * math.cos(math.radians(-2.9)), p[1] * 110_574)


def _from_meters(p: Point) -> Point:
    return (p[0] / (111_320 * math.cos(math.radians(-2.9))), p[1] / 110_574)


def _point_on_segment(p: Point, a: Point, b: Point) -> Point:
    """The point of the segment a-b closest to p."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length_squared = dx * dx + dy * dy
    if length_squared == 0:
        return a
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length_squared))
    return (a[0] + t * dx, a[1] + t * dy)


def _crossing(a: Point, b: Point, c: Point, d: Point) -> Point | None:
    """Where the segments a-b and c-d cross, in metres."""
    r = (b[0] - a[0], b[1] - a[1])
    s = (d[0] - c[0], d[1] - c[1])
    denominator = r[0] * s[1] - r[1] * s[0]
    if not denominator:
        return None
    t = ((c[0] - a[0]) * s[1] - (c[1] - a[1]) * s[0]) / denominator
    u = ((c[0] - a[0]) * r[1] - (c[1] - a[1]) * r[0]) / denominator
    if not (0 <= t <= 1 and 0 <= u <= 1):
        return None
    return (a[0] + t * r[0], a[1] + t * r[1])


def _closest_approach(first: Segment, second: Segment) -> tuple[float, Point]:
    """Metres between two segments and the point where they cross (or come closest)."""
    a, b = _to_meters(first[0]), _to_meters(first[1])
    c, d = _to_meters(second[0]), _to_meters(second[1])
    crossing = _crossing(a, b, c, d)
    if crossing:
        return 0.0, _from_meters(crossing)
    # They do not cross: the closest pair of points, starting from the ends of each one.
    best = (math.inf, a)
    for p, q in (
        (a, _point_on_segment(a, c, d)),
        (b, _point_on_segment(b, c, d)),
        (_point_on_segment(c, a, b), c),
        (_point_on_segment(d, a, b), d),
    ):
        distance = math.hypot(p[0] - q[0], p[1] - q[1])
        if distance < best[0]:
            best = (distance, ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2))
    return best[0], _from_meters(best[1])


def _matching_streets(name: str, streets: Features) -> Features:
    """The streets whose name has the wanted words (allows one typo: "MARICAL LAMAR")."""
    wanted = _words(name)
    if not wanted:
        return []
    exact, with_typo = [], []
    for street in streets:
        names = [street["properties"]["nombre"], *street["properties"].get("otros_nombres", [])]
        hits = max(sum(w in set(_words(n)) for w in wanted) for n in names)
        if hits == len(wanted):
            exact.append(street)
        elif len(wanted) > 1 and hits >= len(wanted) - 1:
            with_typo.append(street)
    # A typo counts only if no street fits exactly: "Mariscal Sucre" is not "Mariscal Lamar".
    return exact or with_typo


def _approaches(street: dict[str, Any], other: dict[str, Any]) -> Iterator[tuple[float, Point]]:
    """How close each pair of nearby segments of two streets comes, and where."""
    for first in _segments(street["geometry"]):
        for second in _segments(other["geometry"]):
            # Quick discard: segments more than a few hundred metres apart do not cross.
            (lon1, lat1), (lon2, lat2) = first[0][:2], second[0][:2]
            if abs(lon1 - lon2) > _FAR_SEGMENTS or abs(lat1 - lat2) > _FAR_SEGMENTS:
                continue
            yield _closest_approach(first, second)


def locate_corner(address: str, streets: Features, approx_lat: float | None = None) -> Point | None:
    """(lon, lat) of the crossing of the two streets in an "A Y B" address, or None if they do
    not meet.

    When an approximate latitude is known (the source's is usually right even if the longitude
    is not), crossings far from it are discarded.
    """
    parts = re.split(r"(?i)\s+(?:y|e|esquina)\s+", clean(address), maxsplit=1)
    if len(parts) != 2:
        return None
    first_matches = _matching_streets(parts[0], streets)
    second_matches = _matching_streets(parts[1], streets)
    approaches = [
        (meters, point)
        for a in first_matches
        for b in second_matches
        if a is not b
        for meters, point in _approaches(a, b)
        if approx_lat is None or abs(point[1] - approx_lat) <= _MAX_LATITUDE_GAP
    ]
    meters, point = min(approaches, key=lambda m: m[0], default=(math.inf, None))
    return point if meters <= _MAX_CORNER_GAP_M else None


# ---------- The four CSV files ----------


def _point(kind: str, place: Point, properties: dict[str, Any]) -> dict[str, Any]:
    lon, lat = place
    return {
        "type": "Feature",
        "properties": {"tipo": kind, **{k: v for k, v in properties.items() if v is not None}},
        "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]},
    }


def parse_wifi(text: str) -> tuple[Features, int]:
    points, discarded = [], 0
    for row in _rows(text):
        place = geographic(row.get("latitud", ""), row.get("longitud", ""))
        if not place:
            discarded += 1
            continue
        # The network is in "TIPO" (ZONA WIFI "AMOR POR CUENCA_ETAPA"); the place, in the address.
        network_name = re.sub(r"(?i)^zona wifi\s*", "", row.get("tipo", "")).strip('" ')
        network_name = proper_name(network_name.replace("_", " ")).replace(" Por ", " por ")
        properties = {
            "nombre": _address(row.get("direccion")) or "Zona WiFi",
            "red": network_name or None,
            "horario": schedule(row.get("horario")),
        }
        points.append(_point("wifi", place, properties))
    return points, discarded


def _market_corner(row: dict[str, str], streets: Features) -> Point | None:
    try:
        approx_lat = fix_coordinate(row.get("latitud", ""), 1)
    except ValueError:
        approx_lat = None
    return locate_corner(row.get("direccion", ""), streets, approx_lat)


def parse_markets(text: str, streets: Features | None = None) -> tuple[Features, int]:
    """The markets; those with a broken longitude are located by their corner."""
    points, discarded = [], 0
    for row in _rows(text):
        place = geographic(row.get("latitud", ""), row.get("longitud", ""), MARKETS_BOX)
        if not place and streets:
            place = _market_corner(row, streets)
        if not place:
            discarded += 1
            continue
        properties = {
            "nombre": proper_name(row.get("nombre", "Mercado")),
            "direccion": _address(row.get("direccion")),
            "horario": schedule(row.get("horario")),
        }
        points.append(_point("mercado", place, properties))
    return points, discarded


def parse_batteries(text: str) -> tuple[Features, int]:
    points, discarded = [], 0
    for row in _rows(text):
        if "PILAS" not in row.get("programas", "").upper():
            continue
        place = from_utm(row.get("x", ""), row.get("y", ""))
        if not place:
            discarded += 1
            continue
        properties = {
            "nombre": proper_name(row.get("establecimiento", "Punto de acopio")),
            "direccion": _address(row.get("direccion")),
            "telefono": _value(row.get("telefono")),
        }
        points.append(_point("pilas", place, properties))
    return points, discarded


def parse_guard_posts(text: str) -> tuple[Features, int]:
    """One point per post: the source repeats the same one with several units and schedules."""
    by_place: dict[tuple[str, float, float], dict[str, Any]] = {}
    discarded = 0
    for row in _rows(text):
        place = geographic(row.get("latitud", ""), row.get("longitud", ""))
        if not place:
            discarded += 1
            continue
        name = proper_name(row.get("destacamento", "Guardia Ciudadana"))
        name = re.sub(r"(?i)^ecu 911.*", "ECU 911", name)
        key = (name, round(place[0], 4), round(place[1], 4))
        hours = schedule(row.get("horario"))
        if key in by_place:
            # If any unit works around the clock, that is the post's schedule.
            if hours and "24 horas" in hours["es"]:
                by_place[key]["properties"]["horario"] = hours
            continue
        properties = {
            "nombre": name,
            "direccion": _address(row.get("direccion")),
            "telefono": _value(row.get("telefono")),
            "horario": hours,
        }
        by_place[key] = _point("guardia", place, properties)
    return list(by_place.values()), discarded


class NearbyPlacesSource(Source):
    """Free WiFi, markets, battery drop-off points and guard posts."""

    key = "cerca"

    def fetch(self) -> SourceResult:
        streets = json.loads(decode(self._download(STREETS)))["features"]
        points: Features = []
        sources: dict[str, Any] = {}
        summary: dict[str, Any] = {}
        for layer, dataset in DATASET_CATALOG.items():
            package = package_record(self._download, dataset)
            resource = latest_csv(package)
            text = decode(self._download(resource["url"]))
            layer_points, discarded = self._parse(layer, text, streets)
            if not layer_points:
                raise ValueError(f"{layer}: ningún punto quedó ubicado en Cuenca")
            points += layer_points
            sources[layer] = self._layer_metadata(package, resource, discarded)
            summary[layer] = len(layer_points)
            if discarded:
                summary[f"{layer}_descartados"] = discarded
        return SourceResult(
            files={"ciudad/cerca.geojson": self._collection(points, sources)}, summary=summary
        )

    @staticmethod
    def _parse(layer: str, text: str, streets: Features) -> tuple[Features, int]:
        if layer == "mercados":
            return parse_markets(text, streets)
        parsers = {"wifi": parse_wifi, "pilas": parse_batteries, "guardia": parse_guard_posts}
        return parsers[layer](text)

    @staticmethod
    def _layer_metadata(
        package: dict[str, Any], resource: dict[str, Any], discarded: int
    ) -> dict[str, Any]:
        # When the city's file is from: the page shows it next to the places.
        file_date = str(resource.get("last_modified") or resource.get("created") or "")[:10]
        return {
            **package_metadata(package, resource),
            "fecha": file_date or None,
            "descartados": discarded,
        }

    @staticmethod
    def _collection(points: Features, sources: dict[str, Any]) -> dict[str, Any]:
        return {
            "type": "FeatureCollection",
            "metadata": {
                "titulo": "Servicios cerca de tu calle",
                "nota": "WiFi gratis, mercados, puntos para dejar pilas usadas y destacamentos de "
                "la Guardia Ciudadana. Los puntos cuyas coordenadas no caen en Cuenca se "
                "descartan (ver descartados en cada fuente).",
                "fuentes": sources,
            },
            "features": points,
        }
