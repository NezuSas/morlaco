"""Shapes of the bus lines and the tram, from the Cuenca en Datos portal.

The "Rutas de transporte público" dataset includes a shapefile (ZIP) with the path of every
line in each direction, in UTM 17 South coordinates. Besides the lines it has the "alargues"
(extensions of some lines to farther neighbourhoods), the feeder lines and the tram.

Note: the last published shapefile is from September 2022; some lines have changed since.
Schedules and frequencies come from the routes CSV, which is more up to date.

For the lines in IDE_LINES the shape is taken from the WFS service of the city's IDE (spatial
data infrastructure), which publishes the same layer with those lines already corrected: the
IDE's line 4 goes by Mall del Río and the IESS, like the April 2026 route, while the
shapefile's still goes by Feria Libre; the IDE's line 27 climbs Tarqui up to Pío Bravo
("Tarqui y Sangurima" in the route), while the shapefile's turns off at Estévez de Toral.
"""

from __future__ import annotations

import heapq
import io
import json
import math
import re
import zipfile
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

import shapefile

from morlaco.common import clean, proper_name
from morlaco.geo import utm_to_geographic
from morlaco.sources.streets import simplify

_EXTENSION_PREFIX = re.compile(r"^ALARGUE\s+(?:IDA?N?|RETORNO|ID)?\s*", re.IGNORECASE)
_LINE_PREFIX = re.compile(r"^(L|A|T)(\d+[A-Z]?)\s+(.*)$")

_M_PER_DEGREE = 111_320
_COS = math.cos(math.radians(-2.9))

IDE_WFS = "https://ide.cuenca.gob.ec/geoserver/ows"
IDE_PAGE = f"{IDE_WFS}?service=WFS&request=GetCapabilities"

# What the map cannot draw yet and which source is missing to do so. It is not filled in by
# hand: joining by streets a stretch only described in words would be making the route up. It is
# published in lineas.geojson (metadata.trazados_pendientes) so the web and the app can say it.
PENDING_SHAPES: list[dict[str, object]] = [
    {
        "lineas": ["100"],
        "que": "El trazado sí se dibuja (shapefile de 2022). Falta la lista de calles: el CSV de "
        "recorridos de abril de 2026 del portal Cuenca en Datos no trae la línea 100.",
        "falta": "El recorrido de la línea 100 en el portal Cuenca en Datos.",
    },
    {
        "lineas": ["18"],
        "que": "El alargue a Yunga está en el shapefile, pero queda a más de 3 km de la línea y no "
        "se sabe por qué calles se une; no se dibuja.",
        "falta": "El recorrido oficial del alargue a Yunga (EMOV o Dirección de Movilidad).",
    },
    {
        "lineas": ["1", "5", "10", "13", "14", "23", "26"],
        "que": "Las ampliaciones desde agosto y septiembre de 2026 (Llacao, Altiplano, Bibín y "
        "Checa, Racar, hospital de El Valle, Cabullán, Tixán y Santa Rosa) solo se describen en "
        "prensa; ni el portal ni la IDE tienen su geometría. Se avisan en texto "
        "(datos/manual/transporte.json).",
        "falta": "El trazado actualizado (shapefile, GeoJSON o GTFS) de la EMOV o de la "
        "Dirección de Movilidad.",
    },
]
# Lines whose IDE shape is newer than the shapefile's (compared on 2026-11-19).
IDE_LINES = ("4", "27")
# Morlaco's street index (OpenStreetMap), to join loose extensions to their line.
STREETS = "https://nezusas.github.io/morlaco/datos/calles/calles.geojson"
# The shapes already published: if the IDE does not answer, its lines are taken from here.
PUBLISHED_LINES = "https://nezusas.github.io/morlaco/datos/buses/lineas.geojson"
_KIND_ORDER = {"linea": 0, "alimentador": 1, "tranvia": 2, "alargue": 3}


def latest_zip(package: dict[str, Any]) -> dict[str, Any]:
    """The most recent ZIP with geometry of a CKAN dataset."""
    zips = [
        r
        for r in package.get("resources", [])
        if (r.get("format") or "").upper() == "ZIP" and "geo" in (r.get("name") or "").lower()
    ]
    if not zips:
        raise ValueError(f"El conjunto {package.get('name')!r} no tiene un ZIP con geometría")
    return max(zips, key=lambda r: r.get("created") or "")


def describe(record: dict[str, Any]) -> dict[str, Any]:
    """Line, kind, destination and direction of a shapefile record."""
    name = clean(record.get("name"))
    arrow = clean(record.get("direction"))
    if name.upper().startswith("ALARGUE"):
        kind = "alargue"
        line = clean(record.get("linename"))
        toward = proper_name(_EXTENSION_PREFIX.sub("", name))
        if not arrow:
            arrow = "<" if "RETORNO" in name.upper() else ">"
    else:
        match = _LINE_PREFIX.match(name)
        if not match:
            raise ValueError(f"No se reconoce la línea en {name!r}")
        letter, number, destination = match.groups()
        toward = proper_name(destination)
        if letter == "T":
            kind, line = "tranvia", "Tranvía"
        elif letter == "A":
            kind, line = "alimentador", f"A{number}"
        else:
            kind, line = "linea", number

    return {
        "linea": line,
        "tipo": kind,
        "hacia": toward,
        "sentido": {">": "ida", "<": "retorno"}.get(arrow, ""),
        "empresa": clean(record.get("empresa")),
        "nombre_original": name,
    }


def _length_km(text: str) -> float | None:
    match = re.search(r"[\d.]+", text or "")
    return float(match.group()) if match else None


def _open_shapefile(zip_content: bytes) -> shapefile.Reader:
    """Opens the shapefile inside the ZIP; fails if it is incomplete or not in UTM 17 South."""
    file = zipfile.ZipFile(io.BytesIO(zip_content))
    names = {n.rsplit(".", 1)[-1].lower(): n for n in file.namelist()}
    missing = {"shp", "shx", "dbf"} - set(names)
    if missing:
        raise ValueError(f"Al shapefile le faltan: {', '.join(sorted(missing))}")
    encoding = "utf-8"
    if "cpg" in names:
        encoding = file.read(names["cpg"]).decode("ascii", "ignore").strip() or encoding
    prj = file.read(names["prj"]).decode("utf-8", "ignore") if "prj" in names else ""
    if prj and "UTM_Zone_17S" not in prj.replace(" ", "_"):
        raise ValueError("Se esperaban coordenadas UTM zona 17 Sur")
    return shapefile.Reader(
        shp=io.BytesIO(file.read(names["shp"])),
        shx=io.BytesIO(file.read(names["shx"])),
        dbf=io.BytesIO(file.read(names["dbf"])),
        encoding=encoding,
    )


def _shape_parts(shape: Any) -> list[list[tuple[float, float]]]:
    """The parts of a shapefile polyline, in lon/lat."""
    limits = [*shape.parts, len(shape.points)]
    return [
        [utm_to_geographic(x, y) for x, y in shape.points[begin:end]]
        for begin, end in zip(limits, limits[1:], strict=False)
    ]


def parse_shapefile(zip_content: bytes) -> list[dict[str, Any]]:
    """The lines in the ZIP as GeoJSON features (LineString in lon/lat)."""
    features = []
    for shape_record in _open_shapefile(zip_content).iterShapeRecords():
        record = shape_record.record.as_dict()
        shape = shape_record.shape
        if len(shape.points) < 2:
            continue
        geometry = _geometry(_shape_parts(shape))
        if geometry is None:
            continue
        properties = {**describe(record), "longitud_km": _length_km(record.get("length"))}
        features.append({"type": "Feature", "properties": properties, "geometry": geometry})
    if not features:
        raise ValueError("El shapefile no tiene líneas")
    return sort_features(features)


def _sort_key(feature: dict[str, Any]) -> tuple:
    p = feature["properties"]
    number = re.match(r"\d+", p["linea"])
    return (
        _KIND_ORDER[p["tipo"]],
        int(number.group()) if number else 10**6,
        p["linea"],
        p["sentido"],
        p["hacia"],
    )


def sort_features(features: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(features, key=_sort_key)


def _geometry(parts: list[list[list[float]]]) -> dict[str, Any] | None:
    lines = [simplify([[round(lon, 5), round(lat, 5)] for lon, lat, *_ in p]) for p in parts]
    lines = [line for line in lines if len(line) >= 2]
    if not lines:
        return None
    if len(lines) == 1:
        return {"type": "LineString", "coordinates": lines[0]}
    return {"type": "MultiLineString", "coordinates": lines}


def ide_url(line: str) -> str:
    """The URL of a line's layer in the IDE, as GeoJSON in lon/lat."""
    params = {
        "service": "WFS",
        "version": "2.0.0",
        "request": "GetFeature",
        "typeNames": f"ide:dmt_linea{line}",
        "outputFormat": "application/json",
        "srsName": "EPSG:4326",
    }
    return f"{IDE_WFS}?{urlencode(params)}"


def parse_ide(content: bytes) -> list[dict[str, Any]]:
    """The features of an `ide:dmt_lineaN` layer, with the same properties as the shapefile."""
    features = []
    for feature in json.loads(content).get("features", []):
        source_geometry = feature.get("geometry") or {}
        parts = source_geometry.get("coordinates") or []
        if source_geometry.get("type") != "MultiLineString":
            parts = [parts]
        geometry = _geometry(parts)
        if geometry is None:
            continue
        record = feature.get("properties") or {}
        properties = {
            **describe(record),
            "longitud_km": _length_km(record.get("length")),
            "fuente": "ide",
        }
        features.append({"type": "Feature", "properties": properties, "geometry": geometry})
    return features


def published_ide(content: bytes, line: str) -> list[dict[str, Any]]:
    """The IDE shapes of a line as they were last published."""
    return [
        f
        for f in json.loads(content).get("features", [])
        if f.get("properties", {}).get("linea") == line
        and f["properties"].get("tipo") == "linea"
        and f["properties"].get("fuente") == "ide"
    ]


def replace_lines(
    features: list[dict[str, Any]], new_features: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Swaps the main shapes (both directions) of every line in `new_features` for the new ones.

    Extensions stay. Fails if `new_features` lacks one of the two directions."""
    directions: dict[str, set[str]] = {}
    for f in new_features:
        p = f["properties"]
        if p["tipo"] == "linea":
            directions.setdefault(p["linea"], set()).add(p["sentido"])
    for line, found in directions.items():
        if found != {"ida", "retorno"}:
            raise ValueError(f"La IDE no trae la ida y el retorno de la línea {line}")
    remaining = [
        f
        for f in features
        if not (f["properties"]["tipo"] == "linea" and f["properties"]["linea"] in directions)
    ]
    replacements = [f for f in new_features if f["properties"]["linea"] in directions]
    return sort_features([*remaining, *replacements])


# ---------- Shapes the source has mislabeled ----------

# A shape that ends this close to a place ends there.
_SAME_END_M = 500


@dataclass(frozen=True)
class ShapeCorrection:
    """A mistake in the 2022 shapefile: a shape whose name and drawing contradict each other.

    It applies only while the source still has that name on a drawing that ends in that place: if
    the city fixes either of them, the correction stops applying by itself."""

    line: str
    labeled: str  # the destination the source gives
    ends_at: tuple[float, float]  # where the drawing really ends (lon, lat)
    toward: str  # the right destination...
    direction: str  # ...and the direction it has in rutas.json
    reverse: bool = False  # the name is right and it is the drawing that is backwards

    def matches(self, feature: dict[str, Any]) -> bool:
        p = feature["properties"]
        if (p["tipo"], p["linea"], p["hacia"]) != ("linea", self.line, self.labeled):
            return False
        end = _points(feature["geometry"])[-1]
        return _meters(end, list(self.ends_at)) <= _SAME_END_M

    def apply(self, feature: dict[str, Any]) -> dict[str, Any]:
        properties = {
            **feature["properties"], "hacia": self.toward, "sentido": self.direction,
        }  # fmt: skip
        geometry = feature["geometry"]
        return {
            **feature,
            "properties": properties,
            "geometry": _reversed(geometry) if self.reverse else geometry,
        }


def _reversed(geometry: dict[str, Any]) -> dict[str, Any]:
    coordinates = geometry["coordinates"]
    if geometry["type"] == "LineString":
        return {**geometry, "coordinates": coordinates[::-1]}
    return {**geometry, "coordinates": [part[::-1] for part in coordinates[::-1]]}


SHAPE_CORRECTIONS = [
    # 16 and 22: each drawing has the other one's name (the one «hacia Racar» ends at the Hospital
    # del Río).
    ShapeCorrection("16", "Hospital del Río", (-79.03625, -2.85471), "Racar", "retorno"),
    ShapeCorrection("16", "Racar", (-78.96082, -2.89239), "Hospital del Río", "ida"),
    ShapeCorrection(
        "22", "Universidad del Azuay", (-79.05766, -2.91808), "Ricardo Durán", "retorno"
    ),
    ShapeCorrection("22", "Ricardo Durán", (-78.99992, -2.91787), "Universidad del Azuay", "ida"),
    # 11B: the one to Centenario is drawn from Centenario to San Pedro, and both say "retorno".
    ShapeCorrection("11B", "Centenario", (-78.99838, -2.94478), "Centenario", "ida", reverse=True),
    # 31 and 33: the names are swapped. The 31 ends at the Santa María neighbourhood of Llacao (the
    # city's stop 101204) and the 33 at La Raya, 5 km north (OpenStreetMap way 362066171); that is
    # also what the city's timetables and Consorcio SIR's table say.
    ShapeCorrection("31", "La Raya", (-78.95098, -2.83318), "Llacao", "retorno"),
    ShapeCorrection("33", "Llacao", (-78.94627, -2.79313), "La Raya", "retorno"),
]


def correct_shapes(features: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    """The features with the known mistakes fixed, and the list of those fixed."""
    output, corrected = [], []
    for feature in features:
        correction = next((c for c in SHAPE_CORRECTIONS if c.matches(feature)), None)
        output.append(correction.apply(feature) if correction else feature)
        if correction:
            corrected.append(f"{correction.line} {correction.direction} {correction.toward}")
    return sort_features(output), corrected


# ---------- Loose extensions: joining them to their line along the streets ----------

# An extension that starts or ends this close to its line is already joined.
JOINED_M = 150
# Beyond this it is not joined: that would be making a route up.
MAX_JOIN_M = 3000
# Street vertices closer than this count as the same crossing (the street index is simplified
# and crossings do not always share the point).
_CROSSING_M = 12
# A street vertex closer than this to the line is a place where the bus can leave it.
_ON_LINE_M = 25
# What changing streets "costs": a bus stays on the same road rather than zigzag through small
# streets to save a few metres (the 8 to Dolorosa stays on Camino del Tejar).
_STREET_CHANGE_M = 400
# Side, in degrees, of the cells used to look for nearby vertices.
_CELL_DEGREES = 0.0002


def _meters(a: list[float], b: list[float]) -> float:
    return math.hypot((a[0] - b[0]) * _M_PER_DEGREE * _COS, (a[1] - b[1]) * _M_PER_DEGREE)


def _meters_to_segment(p: list[float], a: list[float], b: list[float]) -> float:
    ax, ay = (a[0] - p[0]) * _M_PER_DEGREE * _COS, (a[1] - p[1]) * _M_PER_DEGREE
    bx, by = (b[0] - p[0]) * _M_PER_DEGREE * _COS, (b[1] - p[1]) * _M_PER_DEGREE
    dx, dy = bx - ax, by - ay
    length_squared = dx * dx + dy * dy
    t = 0.0 if not length_squared else max(0.0, min(1.0, -(ax * dx + ay * dy) / length_squared))
    return math.hypot(ax + t * dx, ay + t * dy)


def _meters_to_line(p: list[float], line: list[list[float]]) -> float:
    segments = zip(line, line[1:], strict=False)
    return min((_meters_to_segment(p, a, b) for a, b in segments), default=math.inf)


def _points(geometry: dict[str, Any]) -> list[list[float]]:
    if geometry["type"] == "LineString":
        return geometry["coordinates"]
    return [p for part in geometry["coordinates"] for p in part]


class StreetGraph:
    """The street index as a graph: vertices and stretches (with their street's name), with
    the crossings joined."""

    def __init__(self, streets: dict[str, Any]) -> None:
        self.points: list[list[float]] = []
        self._neighbors: list[list[tuple[int, float, str | None]]] = []
        self._index: dict[tuple[float, float], int] = {}
        for street in streets.get("features", []):
            self._add_street(street)
        self._join_crossings()

    def _add_street(self, street: dict[str, Any]) -> None:
        name = (street.get("properties") or {}).get("nombre")
        geometry = street.get("geometry") or {}
        parts = geometry.get("coordinates", [])
        if geometry.get("type") == "LineString":
            parts = [parts]
        for part in parts:
            for a, b in zip(part, part[1:], strict=False):
                i, j = self._vertex(a), self._vertex(b)
                if i != j:
                    self._connect(i, j, _meters(a, b), name)

    def _vertex(self, p: list[float]) -> int:
        key = (round(p[0], 5), round(p[1], 5))
        if key not in self._index:
            self._index[key] = len(self.points)
            self.points.append([key[0], key[1]])
            self._neighbors.append([])
        return self._index[key]

    def _connect(self, i: int, j: int, meters: float, name: str | None) -> None:
        self._neighbors[i].append((j, meters, name))
        self._neighbors[j].append((i, meters, name))

    def _join_crossings(self) -> None:
        """Connects vertices of different streets that are very close together."""
        grid: dict[tuple[int, int], list[int]] = {}
        for i, (lon, lat) in enumerate(self.points):
            grid.setdefault((int(lon / _CELL_DEGREES), int(lat / _CELL_DEGREES)), []).append(i)
        for (cx, cy), vertices in grid.items():
            around = [(cx + dx, cy + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
            nearby = [k for cell in around for k in grid.get(cell, [])]
            for i in vertices:
                for k in nearby:
                    if i < k and (d := _meters(self.points[i], self.points[k])) <= _CROSSING_M:
                        self._connect(i, k, d, None)

    def nearest(self, p: list[float], maximum: float = 60) -> int | None:
        best = min(range(len(self.points)), key=lambda i: _meters(p, self.points[i]), default=None)
        return best if best is not None and _meters(p, self.points[best]) <= maximum else None

    def near_lines(self, lines: list[list[list[float]]], maximum: float) -> set[int]:
        """The vertices within `maximum` metres of any of the lines."""
        return {
            i
            for i, p in enumerate(self.points)
            if min(_meters_to_line(p, line) for line in lines) <= maximum
        }

    def cheapest_path(
        self, start: int, goals: set[int], maximum: float
    ) -> list[list[float]] | None:
        """The cheapest path along the streets from any of the goals to the start vertex.

        Its cost is its metres plus _STREET_CHANGE_M for each change of street. Its real length
        does not exceed `maximum`."""
        State = tuple[int, str | None]  # vertex and street it was reached by
        begin: State = (start, None)
        costs: dict[State, float] = {begin: 0.0}
        came_from: dict[State, State] = {}
        queue: list[tuple[float, float, int, str]] = [(0.0, 0.0, start, "")]
        while queue:
            cost, length, vertex, street = heapq.heappop(queue)
            current: State = (vertex, street or None)
            if cost > costs.get(current, math.inf) or length > maximum:
                continue
            if vertex in goals:
                path = [current]
                while path[-1] in came_from:
                    path.append(came_from[path[-1]])
                return [self.points[i] for i, _ in path]  # from the goal (the line) to the start
            for neighbor, meters, name in self._neighbors[vertex]:
                changes_street = bool(street and name and name != street)
                following: State = (neighbor, name or street or None)
                new_cost = cost + meters + (_STREET_CHANGE_M if changes_street else 0)
                if new_cost < costs.get(following, math.inf):
                    costs[following] = new_cost
                    came_from[following] = current
                    heapq.heappush(queue, (new_cost, length + meters, neighbor, following[1] or ""))
        return None


class ExtensionJoiner:
    """Joins to their line, along the streets, the extensions that do not touch it.

    In the 2022 shapefile some extensions start far from their line: the 8 to Dolorosa starts
    at De los Ladrilleros, while the line leaves Camino del Tejar for Ordóñez Lasso almost
    900 m before; the Dolorosa bus stays on Camino del Tejar. That stretch is filled in along
    the streets (MAX_JOIN_M at most) and noted in the "union_calles_m" property."""

    def __init__(self, features: list[dict[str, Any]], streets: dict[str, Any]) -> None:
        self._streets = streets
        self._street_graph: StreetGraph | None = None
        self._lines: dict[str, list[list[list[float]]]] = {}
        for f in features:
            if f["properties"]["tipo"] != "alargue":
                self._lines.setdefault(f["properties"]["linea"], []).append(_points(f["geometry"]))

    def join(self, feature: dict[str, Any]) -> dict[str, Any] | None:
        """The extension joined to its line; None if there is nothing to join."""
        properties = feature["properties"]
        lines = self._lines.get(properties["linea"], [])
        if properties["tipo"] != "alargue" or not lines:
            return None
        points = _points(feature["geometry"])
        gaps = [
            min(_meters_to_line(end, line) for line in lines) for end in (points[0], points[-1])
        ]
        if min(gaps) <= JOINED_M:
            return None
        # It is joined by the end closest to the line.
        at_start = gaps[0] <= gaps[1]
        link = self._path_to(points[0] if at_start else points[-1], lines)
        if not link:
            return None
        coordinates = [*link, *points] if at_start else [*points, *link[::-1]]
        length = sum(_meters(a, b) for a, b in zip(link, link[1:], strict=False))
        return {
            **feature,
            "properties": {**properties, "union_calles_m": round(length)},
            "geometry": {"type": "LineString", "coordinates": coordinates},
        }

    def _path_to(
        self, end: list[float], lines: list[list[list[float]]]
    ) -> list[list[float]] | None:
        """The path along the streets from the lines to the end of the extension."""
        graph = self._graph()
        start = graph.nearest(end)
        goals = graph.near_lines(lines, _ON_LINE_M)
        if start is None or not goals:
            return None
        return graph.cheapest_path(start, goals, MAX_JOIN_M)

    def _graph(self) -> StreetGraph:
        # Built only when some extension needs it: the street index is large.
        self._street_graph = self._street_graph or StreetGraph(self._streets)
        return self._street_graph


def join_extensions(
    features: list[dict[str, Any]], streets: dict[str, Any]
) -> tuple[list[dict[str, Any]], list[str]]:
    """The features with their loose extensions joined, and the list of those joined."""
    joiner = ExtensionJoiner(features, streets)
    output, joined = [], []
    for feature in features:
        extended = joiner.join(feature)
        output.append(extended or feature)
        if extended:
            p = extended["properties"]
            joined.append(f"{p['linea']} {p['sentido']} {p['hacia']} ({p['union_calles_m']} m)")
    return output, joined
