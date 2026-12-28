"""Street index of Cuenca, from OpenStreetMap.

It lets the page search addresses without an external service: in Cuenca addresses are given
as intersections ("Av. Solano y Remigio Crespo"), and finding them takes the geometry of
every street.

All named roads in the city are downloaded through the Overpass API, grouped by name, and
their shape is simplified (a few metres of tolerance) to keep the file small.

The same query brings the named parishes, neighbourhoods, sectors and housing developments:
they make it possible to search "Totoracocha" and to tell whether a water outage announced by
sector is nearby. Each one is stored as a point (its own, or the centre of its area), not as
an outline.

It also brings hospitals and health centres (the closest emergency hospital and public health
centre to every street) and all the pharmacies: ARCSA only publishes those on duty (the ones
open at night), but almost all of them serve people during the day.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Iterable, Sequence
from typing import Any

from morlaco.common import SourceResult, clean, decode, proper_name, strip_accents
from morlaco.sources import overpass, parish_centers
from morlaco.sources.base import Source
from morlaco.typos import fix_typos

# South, west, north, east: the city of Cuenca and its immediate surroundings.
BOX = (-2.98, -79.10, -2.82, -78.92)
_OVERPASS_BOX = f"({BOX[0]},{BOX[1]},{BOX[2]},{BOX[3]})"
# What OpenStreetMap calls a neighbourhood, a sector or a settlement.
PLACES = ("town", "suburb", "village", "quarter", "neighbourhood", "hamlet", "locality")
# When a name appears twice, the first kind in this list wins. "parroquia" are the
# 36 parishes of Cuenca (see parish_centers) and "urbanizacion" the named residential areas.
PLACE_ORDER = (
    "parroquia",
    "town",
    "suburb",
    "village",
    "quarter",
    "neighbourhood",
    "urbanizacion",
    "hamlet",
    "locality",
)
_PLACES_QUERY = (
    f'node["place"~"^({"|".join(PLACES)})$"]["name"]{_OVERPASS_BOX};'
    f'relation["boundary"="administrative"]["admin_level"="9"]["name"]{_OVERPASS_BOX};'
    f'way["landuse"="residential"]["name"]{_OVERPASS_BOX};'
    f"{parish_centers.query()}"
)
_HEALTH_QUERY = (
    f'nwr["amenity"="hospital"]{_OVERPASS_BOX};'
    f'nwr["amenity"="clinic"]["name"~"centro de salud|subcentro|hospital",i]{_OVERPASS_BOX};'
)
_PHARMACIES_QUERY = (
    f'nwr["amenity"="pharmacy"]{_OVERPASS_BOX};nwr["healthcare"="pharmacy"]{_OVERPASS_BOX};'
)
QUERY = (
    "[out:json][timeout:150];"
    f'way["highway"]["name"]{_OVERPASS_BOX};'
    "out tags geom;"
    f"({_PLACES_QUERY});"
    "out tags center;"
    f"({_HEALTH_QUERY});"
    "out tags center;"
    f"({_PHARMACIES_QUERY});"
    "out tags center;"
)
# A public health centre, by its name; and what is not general care (dentists, rehabilitation,
# laboratories...), which is no answer to "where do I go if I get sick".
_HEALTH_CENTER = re.compile(r"centro\s+de\s+salud|sub\s*centro", re.IGNORECASE)
_NOT_GENERAL = re.compile(
    r"dental|dent\b|rehabilit|fisio|adicci|psiqui|narc[oó]tic|c[aá]ncer|solca|di[aá]lisis|"
    r"emociones|adn\b|redux|reposo|inspi|laborator|ambulancia|cruz roja|crie|\bidi\b",
    re.IGNORECASE,
)
# Hospitals of the armed forces and the police mostly serve their own people.
_RESTRICTED_HOSPITAL = re.compile(r"militar|polic[ií]a", re.IGNORECASE)
_HOSPITAL_OR_CLINIC = re.compile(r"hospital|cl[ií]nica", re.IGNORECASE)
# When a name appears twice, the first kind in this list wins.
_HEALTH_ORDER = ("emergencias", "centro_salud", "hospital")

# Of two health places this close, one whose name is contained in the other's is the same one
# seen twice: "Hospital del Río" and "Hospital Universitario del Río".
_SAME_HEALTH_M = 60
# A name that names nothing: nobody looks for "condominio".
_GENERIC_PLACE = re.compile(r"(condominio|departamento|edificio|terr+eno)s?", re.IGNORECASE)

# A street "name" that is a note about the road: "Entrada privada", "Calle sin nombre".
_NOTE_NOT_NAME = re.compile(r"\bprivad[ao]s?\b|\bsin nombre\b|\bno tiene nombre\b", re.IGNORECASE)

# Roads that are no use to locate an address.
EXCLUDED = {
    "path",
    "steps",
    "footway",
    "track",
    "service",
    "cycleway",
    "bridleway",
    "proposed",
    "construction",
    "platform",
    "corridor",
}
# Importance of each kind of road, to break ties in searches (higher is more important).
RANK = {
    "motorway": 9,
    "trunk": 8,
    "primary": 7,
    "secondary": 6,
    "tertiary": 5,
    "unclassified": 4,
    "residential": 3,
    "living_street": 2,
    "pedestrian": 2,
}
OTHER_NAMES = ("alt_name", "old_name", "official_name", "short_name", "loc_name")
TOLERANCE_METERS = 4.0
# Two pharmacies with the same name this close are the same one seen twice (the shop and its
# building); likewise an unnamed one this close to any other.
_SAME_NAME_M = 25
_UNNAMED_M = 40
_METERS_PER_DEGREE = 111_320


def _to_meters(point: list[float], ref_latitude: float) -> tuple[float, float]:
    lon, lat = point
    return lon * _METERS_PER_DEGREE * math.cos(math.radians(ref_latitude)), lat * _METERS_PER_DEGREE


def _segment_distance(p, a, b) -> float:
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    length_squared = dx * dx + dy * dy
    if length_squared == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length_squared))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def simplify(line: list[list[float]], tolerance: float = TOLERANCE_METERS) -> list[list[float]]:
    """Douglas-Peucker over lon/lat, with the tolerance in metres."""
    if len(line) <= 2:
        return line
    ref = line[0][1]
    meters = [_to_meters(p, ref) for p in line]
    keep = [False] * len(line)
    keep[0] = keep[-1] = True
    stack = [(0, len(line) - 1)]
    while stack:
        begin, end = stack.pop()
        largest, index = 0.0, -1
        for i in range(begin + 1, end):
            d = _segment_distance(meters[i], meters[begin], meters[end])
            if d > largest:
                largest, index = d, i
        if index != -1 and largest > tolerance:
            keep[index] = True
            stack.extend([(begin, index), (index, end)])
    return [p for p, ok in zip(line, keep, strict=True) if ok]


def _elements(content: bytes) -> list[dict[str, Any]]:
    return json.loads(decode(content)).get("elements", [])


def _point(element: dict[str, Any]) -> dict[str, Any] | None:
    """Where the element is: a node has its own point; an area, its centre."""
    return element if element.get("type") == "node" else element.get("center")


def _in_city(lat: float, lon: float) -> bool:
    return BOX[0] <= lat <= BOX[2] and BOX[1] <= lon <= BOX[3]


def _phone(tags: dict[str, str]) -> str | None:
    phone = tags.get("phone") or tags.get("contact:phone")
    return clean(phone.split(";")[0]) if phone else None


def _dialable(phone: str | None) -> str | None:
    """The phone, or None if it has missing or extra digits: better none than somebody else's."""
    digits = re.sub(r"\D", "", phone or "")
    national = re.sub(r"^(?:593|0)0?", "", digits)
    good = r"1[78]00\d{6}|[2-7]\d{7}|9\d{8}|[2-4]\d{6}"
    return phone if re.fullmatch(good, national) else None


def _metadata(title: str, note: str) -> dict[str, str]:
    return {
        "titulo": title,
        "fuente": "OpenStreetMap, vía la API Overpass",
        "atribucion": "© colaboradores de OpenStreetMap",
        "licencia": "Open Database License (ODbL) 1.0",
        "nota": note,
    }


def _other_names(tags: dict[str, str], name: str) -> set[str]:
    names = {fix_typos(clean(n)) for key in OTHER_NAMES for n in (tags.get(key) or "").split(";")}
    return names - {"", name}


def _street_feature(name: str, street: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "Feature",
        "properties": {
            "nombre": name,
            "otros_nombres": sorted(street["others"]),
            "tipo": street["kind"],
            "rango": street["rank"],
        },
        "geometry": {"type": "MultiLineString", "coordinates": sorted(street["lines"])},
    }


def parse_overpass(content: bytes) -> dict[str, Any]:
    """Groups the roads by name into a FeatureCollection of MultiLineString."""
    streets: dict[str, dict[str, Any]] = {}
    for road in _elements(content):
        tags = road.get("tags", {})
        kind = tags.get("highway", "")
        name = fix_typos(clean(tags.get("name")))
        geometry = road.get("geometry") or []
        if not name or _NOTE_NOT_NAME.search(name) or kind in EXCLUDED or len(geometry) < 2:
            continue
        line = [[round(p["lon"], 5), round(p["lat"], 5)] for p in geometry]
        street = streets.setdefault(name, {"others": set(), "rank": 0, "kind": kind, "lines": []})
        street["lines"].append(simplify(line))
        street["others"] |= _other_names(tags, name)
        rank = RANK.get(kind, 1)
        if rank > street["rank"]:
            street["rank"], street["kind"] = rank, kind
    if not streets:
        raise ValueError("Overpass no devolvió calles")
    return {
        "type": "FeatureCollection",
        "metadata": _metadata(
            "Calles de Cuenca con nombre",
            f"Trazado simplificado con una tolerancia de {TOLERANCE_METERS:g} m.",
        ),
        "features": [_street_feature(name, street) for name, street in sorted(streets.items())],
    }


def _keep_most_important(
    places: dict[str, dict[str, Any]], place: dict[str, Any], order: Sequence[str]
) -> None:
    """Adds a place; of two with the same name, the one whose kind comes first in `order` stays."""
    key = strip_accents(place["nombre"].lower())
    previous = places.get(key)
    if previous and order.index(previous["tipo"]) <= order.index(place["tipo"]):
        return
    places[key] = place


def _neighborhood_kind(tags: dict[str, str]) -> str | None:
    if tags.get("boundary") == "administrative":
        # Level 9 also has the communities of a parish, drawn as areas (those of Santa Ana).
        return "hamlet"
    if tags.get("landuse") == "residential":
        return "urbanizacion"
    return tags.get("place")


def _plain(name: str) -> str:
    return strip_accents(name).lower()


def _place(name: str, kind: str, point: dict[str, Any]) -> dict[str, Any]:
    lat, lon = round(point["lat"], 5), round(point["lon"], 5)
    return {"nombre": name, "tipo": kind, "lat": lat, "lon": lon}


def missing_parishes(neighborhoods: dict[str, Any]) -> list[str]:
    """The parishes whose centre OpenStreetMap did not send (someone deleted it there)."""
    found = {place["nombre"] for place in neighborhoods["barrios"] if place["tipo"] == "parroquia"}
    return sorted(set(parish_centers.CENTERS.values()) - found)


def parse_neighborhoods(content: bytes) -> dict[str, Any]:
    """The named neighbourhoods, sectors and settlements: one point each."""
    neighborhoods: dict[str, dict[str, Any]] = {}
    parishes = {_plain(name) for name in parish_centers.CENTERS.values()}
    for element in _elements(content):
        parish = parish_centers.CENTERS.get((element.get("type"), element.get("id")))
        if parish and (point := _point(element)):
            # The parishes of Cuenca count even outside the city: Molleturo is an hour away.
            place = _place(parish, "parroquia", point)
            _keep_most_important(neighborhoods, place, PLACE_ORDER)
            continue
        tags = element.get("tags", {})
        kind = _neighborhood_kind(tags)
        name = fix_typos(clean(tags.get("name")))
        point = _point(element)
        if (
            kind not in PLACE_ORDER
            or not name
            # A parish already comes out with its centre, also if here it lacks the accents.
            or _plain(name) in parishes
            or _GENERIC_PLACE.fullmatch(name)
            or not point
            or "highway" in tags
        ):
            continue
        lat, lon = point["lat"], point["lon"]
        if not _in_city(lat, lon):
            continue
        _keep_most_important(neighborhoods, _place(name, kind, point), PLACE_ORDER)
    return {
        "metadata": _metadata(
            "Barrios, sectores y poblados de Cuenca",
            "Un punto por lugar (no su contorno). tipo es parroquia (su centro "
            "poblado), urbanizacion (área residencial con nombre) o la etiqueta place de "
            "OpenStreetMap: suburb, neighbourhood, quarter, village, hamlet, locality o town.",
        ),
        "barrios": sorted(neighborhoods.values(), key=lambda b: b["nombre"]),
    }


def _health_kind(tags: dict[str, str], name: str) -> str | None:
    """The kind of a hospital or health centre; None if it is not general care."""
    if _NOT_GENERAL.search(name):
        return None
    if _HEALTH_CENTER.search(name):
        return "centro_salud"
    has_emergencies = tags.get("emergency") == "yes" and tags.get("amenity") == "hospital"
    if has_emergencies and not _RESTRICTED_HOSPITAL.search(name):
        return "emergencias"
    return "hospital" if _HOSPITAL_OR_CLINIC.search(name) else None


def parse_health(content: bytes) -> dict[str, Any]:
    """Hospitals and health centres, one point each, without duplicates.

    `tipo` is "emergencias" (a hospital OpenStreetMap marks as having an emergency room),
    "centro_salud" (a health centre or sub-centre) or "hospital" (any other hospital or
    general care clinic)."""
    places: dict[str, dict[str, Any]] = {}
    for element in _elements(content):
        tags = element.get("tags", {})
        name = fix_typos(clean(tags.get("name")))
        point = _point(element)
        if tags.get("amenity") not in {"hospital", "clinic"} or not name or not point:
            continue
        kind = _health_kind(tags, name)
        if kind is None:
            continue
        place = {
            "nombre": proper_name(name) if name.isupper() else name,
            "tipo": kind,
            "lat": round(point["lat"], 5),
            "lon": round(point["lon"], 5),
            "telefono": _dialable(_phone(tags)),
        }
        _keep_most_important(places, place, _HEALTH_ORDER)
    return {
        "metadata": _metadata(
            "Hospitales y centros de salud de Cuenca",
            "tipo: emergencias (hospital marcado con servicio de emergencias), "
            "centro_salud (centro o subcentro de salud) u hospital (otros hospitales y clínicas "
            "de atención general). Sin dentistas, rehabilitación ni laboratorios. Los datos "
            "son de la comunidad: conviene confirmar antes de ir.",
        ),
        "lugares": sorted(_unrepeated(places.values()), key=lambda place: place["nombre"]),
    }


def _unrepeated(places: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """The health places without the same one seen twice: the kind that says most stays (an
    emergency room first) and, of the same kind, the longest name."""

    def words(place: dict[str, Any]) -> set[str]:
        return set(strip_accents(place["nombre"].lower()).split())

    kept: list[dict[str, Any]] = []
    for place in sorted(
        places, key=lambda p: (_HEALTH_ORDER.index(p["tipo"]), -len(p["nombre"]), p["nombre"])
    ):
        if not any(
            (words(place) <= words(other) or words(other) <= words(place))
            and _meters_between(place, other) < _SAME_HEALTH_M
            for other in kept
        ):
            kept.append(place)
    return kept


def _meters_between(a: dict[str, Any], b: dict[str, Any]) -> float:
    """Metres between two nearby {lat, lon} points."""
    dy = (a["lat"] - b["lat"]) * _METERS_PER_DEGREE
    dx = (a["lon"] - b["lon"]) * _METERS_PER_DEGREE * math.cos(math.radians(a["lat"]))
    return math.hypot(dx, dy)


def _pharmacy(element: dict[str, Any]) -> dict[str, Any] | None:
    tags = element.get("tags", {})
    point = _point(element)
    if "pharmacy" not in {tags.get("amenity"), tags.get("healthcare")} or not point:
        return None
    lat, lon = round(point["lat"], 5), round(point["lon"], 5)
    if not _in_city(lat, lon):
        return None
    street = fix_typos(clean(tags.get("addr:street")))
    number = clean(tags.get("addr:housenumber"))
    return {
        "osm": f"{element.get('type', 'node')}/{element.get('id')}",
        "nombre": fix_typos(clean(tags.get("name") or tags.get("brand"))) or None,
        "lat": lat,
        "lon": lon,
        "direccion": " ".join(filter(None, [street, number])) or None,
        "telefono": _phone(tags),
        "horario": clean(tags.get("opening_hours")) or None,
    }


def _is_same_pharmacy(candidate: dict[str, Any], kept: dict[str, Any]) -> bool:
    name = (candidate["nombre"] or "").lower()
    meters = _meters_between(kept, candidate)
    if not name:
        return meters < _UNNAMED_M
    return (kept["nombre"] or "").lower() == name and meters < _SAME_NAME_M


def parse_pharmacies(content: bytes) -> dict[str, Any]:
    """All the pharmacies OpenStreetMap has in Cuenca, one point each.

    Many share a name (the chains), so one is dropped only when it is the same one seen twice:
    the same name within 25 m (the shop and its building), or an unnamed one within 40 m of
    another. `horario` is the opening_hours tag as is (the page interprets it), or null."""
    candidates = [p for element in _elements(content) if (p := _pharmacy(element))]
    # Those with more data first: of two duplicates, the most complete one stays.
    candidates.sort(key=lambda p: -sum(v is not None for v in p.values()))
    pharmacies: list[dict[str, Any]] = []
    for candidate in candidates:
        if not any(_is_same_pharmacy(candidate, kept) for kept in pharmacies):
            pharmacies.append(candidate)
    return {
        "metadata": _metadata(
            "Farmacias de Cuenca",
            "Todas las farmacias que OpenStreetMap tiene en la ciudad, no solo las de "
            "turno. horario es la etiqueta opening_hours de OpenStreetMap tal cual (null si no "
            'la tiene; "24/7" es abierta siempre). nombre es null si no lo tiene. Los datos son '
            "de la comunidad y pueden faltar farmacias: conviene llamar antes de ir.",
        ),
        "farmacias": sorted(pharmacies, key=lambda p: (p["nombre"] or "~", p["lat"], p["lon"])),
    }


class StreetsSource(Source):
    """Streets, neighbourhoods, health centres and pharmacies, in a single Overpass query."""

    key = "calles"

    def fetch(self) -> SourceResult:
        content = overpass.run_query(QUERY, self._download)
        streets = parse_overpass(content)
        neighborhoods = parse_neighborhoods(content)
        health = parse_health(content)
        pharmacies = parse_pharmacies(content)
        missing = missing_parishes(neighborhoods)
        return SourceResult(
            files={
                "calles/calles.geojson": streets,
                "ciudad/barrios.json": neighborhoods,
                "ciudad/salud.json": health,
                "ciudad/farmacias.json": pharmacies,
            },
            summary={
                "calles": len(streets["features"]),
                "tramos": sum(len(f["geometry"]["coordinates"]) for f in streets["features"]),
                "barrios": len(neighborhoods["barrios"]),
                "salud": len(health["lugares"]),
                "farmacias": len(pharmacies["farmacias"]),
                **({"parroquias_sin_centro": missing} if missing else {}),
            },
        )
