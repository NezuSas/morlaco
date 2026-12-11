"""Routes, paths and stops of the urban buses, from the Cuenca en Datos portal.

The portal of Cuenca's city government is a CKAN with an API. The most recent CSV of each dataset
is used:

- Public transport routes: line, company, origin, destination, start time, end time and interval
  between buses, for Monday to Friday, Saturdays and Sundays.
- Path of the routes: the points each line passes through, in order.
- Public transport stops: location and coordinates. In the published CSV the coordinates have
  thousands separators ("-2.895.956" instead of "-2.895956"); here they are corrected, and the
  ones that fall outside Cuenca are discarded.

To those stops are added the ones of the city's IDE (its map server; layer `paradas_bus_total`,
about 1,300) that have no portal stop within 30 m: the portal leaves whole neighborhoods without
stops. The IDE does not say which lines stop at each one (closeness to the path tells that) and it
is an extra: if it does not respond, the ones already published are kept.
"""

from __future__ import annotations

import csv
import io
import json
import math
import re
import sys
from dataclasses import dataclass
from typing import Any

from morlaco import gtfs, network
from morlaco.common import SourceResult, clean, clock, decode, proper_name
from morlaco.sources import route_shapes
from morlaco.sources.base import Source
from morlaco.sources.open_data_portal import (
    download_briefly,
    fix_coordinate,
    latest_csv,
    package_metadata,
    package_record,
)

DATASETS = {
    "rutas": "f15c8808-0d12-4f97-bfd4-3b2f85ea84d1",
    "recorridos": "4c727738-890e-445c-9b20-32df271db766",
    "paradas": "d98292ca-7c70-422a-ac6f-1b43194ff5ba",
}
SERVICE_DAYS = {
    "lunes_viernes": "LUNES_VIERNES",
    "sabados": "SABADOS",
    "domingos": "DOMINGOS",
}
IDE_STOPS = (
    f"{route_shapes.IDE_WFS}?service=WFS&version=2.0.0&request=GetFeature"
    "&typeNames=dahp_movilidad:paradas_bus_total&outputFormat=application/json&srsName=EPSG:4326"
)
PUBLISHED_STOPS = "https://nezusas.github.io/morlaco/datos/buses/paradas.geojson"
# IDE stops carry their number (gid) plus this, so as not to clash with the portal's.
IDE_ID_OFFSET = 100_000
# An IDE stop closer than this to a portal stop is the same one.
SAME_STOP_M = 30
# Two stops with the same name this close are one listed twice (two sides of a street are farther).
REPEATED_STOP_M = 5
# A wide box around the canton of Cuenca, to discard wrong coordinates.
LATITUDE = (-3.25, -2.6)
LONGITUDE = (-79.45, -78.75)


# ---------------------------------------------------------------- portal CSVs


def _rows(text: str) -> list[dict[str, str]]:
    reader = csv.DictReader(io.StringIO(text))
    return [{clean(k).upper(): clean(v) for k, v in row.items() if k} for row in reader]


def _line_order(line: str) -> tuple[int, str]:
    number = re.match(r"\d+", line)
    return (int(number.group()) if number else 10**6, line)


def interval_minutes(text: str) -> int | None:
    """'0:09' -> 9, '1:00' -> 60, '' -> None."""
    text = text.strip()
    if not text:
        return None
    try:
        if ":" not in text:
            return int(text)
        hours, minutes = text.split(":")[:2]
        return int(hours) * 60 + int(minutes)
    except ValueError:
        return None


def parse_routes(text: str) -> list[dict[str, Any]]:
    """The routes with their timetables, sorted by line and direction."""
    routes = [
        {
            "linea": row["LINEA"],
            "compania": row.get("COMPANIA", ""),
            "sentido": row.get("SENTIDO", "").lower(),
            "origen": row.get("ORIGEN", ""),
            "destino": row.get("DESTINO", ""),
            "horarios": {
                key: _timetable(row, column_prefix) for key, column_prefix in SERVICE_DAYS.items()
            },
        }
        for row in _rows(text)
        if row.get("LINEA")
    ]
    routes.sort(key=lambda r: (_line_order(r["linea"]), r["sentido"]))
    return routes


def _timetable(row: dict[str, str], column_prefix: str) -> dict[str, Any] | None:
    """The timetable of a kind of day, or None if there is no service."""
    begin = clock(row.get(f"{column_prefix}_INICIO"))
    end = clock(row.get(f"{column_prefix}_FIN"))
    interval = interval_minutes(row.get(f"{column_prefix}_INTERVALO", ""))
    if begin is None and end is None and interval is None:
        return None
    return {"inicio": begin, "fin": end, "intervalo_min": interval}


_STUCK_DOT = re.compile(r"(?<=[A-Za-z])\.(?=[A-Za-z])")


def parse_paths(text: str) -> list[dict[str, Any]]:
    """Groups the path points by line and direction, keeping the order.

    "sentidos" has the points just as the city publishes them (in capitals and without accents)
    and "pasa_por", the same ones with the name polished to be shown.
    """
    lines: dict[str, dict[str, list[str]]] = {}
    for row in _rows(text):
        line, point = row.get("LINEA"), row.get("PUNTO_RECORRIDO")
        if not line or not point:
            continue
        direction = row.get("SENTIDO", "").lower() or "sin_sentido"
        lines.setdefault(line, {}).setdefault(direction, []).append(point)
    return [
        {
            "linea": line,
            "sentidos": lines[line],
            # "CDLA.ELOY ALFARO" -> "Ciudadela Eloy Alfaro": the stuck abbreviation is split.
            "pasa_por": {
                direction: [proper_name(_STUCK_DOT.sub(". ", p)) for p in points]
                for direction, points in lines[line].items()
            },
        }
        for line in sorted(lines, key=_line_order)
    ]


# ---------------------------------------------------------------- stops


def _in_cuenca(longitude: float, latitude: float) -> bool:
    return LATITUDE[0] <= latitude <= LATITUDE[1] and LONGITUDE[0] <= longitude <= LONGITUDE[1]


def _stop(longitude: float, latitude: float, properties: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "Feature",
        "properties": properties,
        "geometry": {"type": "Point", "coordinates": [longitude, latitude]},
    }


def parse_stops(text: str) -> tuple[dict[str, Any], int]:
    """The portal's stops as a FeatureCollection and how many were discarded."""
    features = []
    discarded = 0
    for row in _rows(text):
        try:
            latitude = fix_coordinate(row.get("LATITUD", ""), 1)
            longitude = fix_coordinate(row.get("LONGITUD", ""), 2)
        except ValueError:
            discarded += 1
            continue
        if not _in_cuenca(longitude, latitude):
            discarded += 1
            continue
        identifier = row.get("N", "")
        properties = {
            "id": int(identifier) if identifier.isdigit() else identifier,
            "ubicacion": row.get("UBICACION", ""),
            "nombre": gtfs.stop_name(row.get("UBICACION", "")),
            "tiene_paleta": row.get("PALETA", "").upper() == "SI",
            "fuente": "portal",
        }
        features.append(_stop(longitude, latitude, properties))
    return {"type": "FeatureCollection", "features": features}, discarded


def parse_ide_stops(content: bytes) -> list[dict[str, Any]]:
    """The stops of the IDE's `paradas_bus_total` layer, in the same format as the portal's and
    with `fuente: "ide"`. The ones without a point or outside Cuenca are skipped."""
    data = json.loads(content)
    if not isinstance(data, dict) or not isinstance(data.get("features"), list):
        raise ValueError("la IDE no devolvió paradas")
    stops = []
    for feature in data["features"]:
        properties = feature.get("properties") or {}
        geometry = feature.get("geometry") or {}
        points = geometry.get("coordinates") or []
        if geometry.get("type") == "Point":
            points = [points]
        gid = properties.get("gid")
        if not points or len(points[0]) < 2 or not isinstance(gid, int):
            continue
        longitude, latitude = (round(float(x), 7) for x in points[0][:2])
        if not _in_cuenca(longitude, latitude):
            continue
        location = clean(properties.get("descripcio") or "")
        stop_properties = {
            "id": IDE_ID_OFFSET + gid,
            "ubicacion": location,
            "nombre": gtfs.stop_name(location),
            "fuente": "ide",
        }
        stops.append(_stop(longitude, latitude, stop_properties))
    return stops


def _meters(a: list[float], b: list[float]) -> float:
    dx = (a[0] - b[0]) * 111_320 * math.cos(math.radians(a[1]))
    dy = (a[1] - b[1]) * 110_574
    return math.hypot(dx, dy)


class _StopGrid:
    """Finds the stops near a point without measuring the distance to all of them."""

    _CELL = 0.001  # degrees, about 110 m

    def __init__(self, stops: list[dict[str, Any]]) -> None:
        self._cells: dict[tuple[int, int], list[list[float]]] = {}
        for stop in stops:
            point = stop["geometry"]["coordinates"]
            self._cells.setdefault(self._cell(point), []).append(point)

    def _cell(self, point: list[float]) -> tuple[int, int]:
        return int(point[0] // self._CELL), int(point[1] // self._CELL)

    def has_stop_near(self, point: list[float], meters: float) -> bool:
        """Is there a stop at less than `meters` (at most a cell) from the point?"""
        cx, cy = self._cell(point)
        return any(
            _meters(point, other) < meters
            for x in (cx - 1, cx, cx + 1)
            for y in (cy - 1, cy, cy + 1)
            for other in self._cells.get((x, y), [])
        )


def add_ide_stops(
    portal: list[dict[str, Any]], ide: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], int]:
    """The portal's stops plus the IDE's that have no portal stop within SAME_STOP_M; and how
    many of the IDE's were left out as repeated."""
    grid = _StopGrid(portal)
    added = [
        stop for stop in ide if not grid.has_stop_near(stop["geometry"]["coordinates"], SAME_STOP_M)
    ]
    return portal + added, len(ide) - len(added)


def merge_repeated_stops(stops: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The stops without the ones the city lists several times (up to nine) with one name and
    one place. The first one stays, with a sign if any of them has it."""
    merged: list[dict[str, Any]] = []
    by_name: dict[str, list[dict[str, Any]]] = {}
    for stop in stops:
        same_name = by_name.setdefault(stop["properties"]["nombre"], [])
        point = stop["geometry"]["coordinates"]
        twin = next(
            (
                s
                for s in same_name
                if _meters(point, s["geometry"]["coordinates"]) < REPEATED_STOP_M
            ),
            None,
        )
        if twin is None:
            stop = {**stop, "properties": dict(stop["properties"])}
            same_name.append(stop)
            merged.append(stop)
        elif stop["properties"].get("tiene_paleta"):
            twin["properties"]["tiene_paleta"] = True
    return merged


# ---------------------------------------------------------------- downloads


@dataclass(frozen=True)
class _Dataset:
    """A dataset of the portal: its record, its metadata and the text of its latest CSV."""

    package: dict[str, Any]
    metadata: dict[str, Any]
    text: str


class IdeReader:
    """Reads line shapes and stops from the city's IDE.

    The IDE is an extra: if it does not respond, that must not bring down routes, timetables and
    stops, so what was already published is used instead. An error in its data is raised.
    """

    def __init__(self, download: network.Downloader) -> None:
        self._download = download
        self._published_lines: bytes | None = None  # downloaded only once, if needed

    def line_shapes(self, line: str) -> tuple[list[dict[str, Any]], bool]:
        """The shapes of a line, and whether the IDE responded (if not, they are the published
        ones). If those cannot be downloaded or lack the line, the IDE's error is raised."""
        try:
            content = download_briefly(self._download, route_shapes.ide_url(line), timeout=45)
            return route_shapes.parse_ide(content), True
        except Exception as error:
            if not network.is_network_error(error):
                raise
            shapes = self._published_shapes(line)
            if not shapes:
                raise error from None
            print(
                f"[aviso] buses: la IDE no responde ({error}); la línea {line} queda con su "
                "trazado ya publicado",
                file=sys.stderr,
            )
            return shapes, False

    def _published_shapes(self, line: str) -> list[dict[str, Any]]:
        try:
            if self._published_lines is None:
                self._published_lines = self._download(route_shapes.PUBLISHED_LINES)
            return route_shapes.published_ide(self._published_lines, line)
        except Exception:
            return []

    def stops(self) -> tuple[list[dict[str, Any]], bool]:
        """The stops, and whether the IDE responded (if not, they are the published ones, or
        none if those cannot be downloaded either)."""
        try:
            return parse_ide_stops(download_briefly(self._download, IDE_STOPS, timeout=60)), True
        except Exception as error:
            if not network.is_network_error(error):
                raise
            print(
                f"[aviso] buses: la IDE no responde ({error}); quedan sus paradas ya publicadas",
                file=sys.stderr,
            )
            return self._published_stops(), False

    def _published_stops(self) -> list[dict[str, Any]]:
        try:
            published = json.loads(self._download(PUBLISHED_STOPS))
            return [f for f in published["features"] if f["properties"].get("fuente") == "ide"]
        except Exception:
            return []


# ---------------------------------------------------------------- the source


class BusesSource(Source):
    """Urban bus routes, paths, line shapes and stops, also as a GTFS feed."""

    key = "buses"

    def fetch(self) -> SourceResult:
        datasets = {key: self._dataset(identifier) for key, identifier in DATASETS.items()}
        ide = IdeReader(self._download)
        lines = self._lines(datasets["rutas"].package, ide)
        routes = parse_routes(datasets["rutas"].text)
        paths = parse_paths(datasets["recorridos"].text)
        stops = self._stops(datasets["paradas"], ide)
        gtfs_files, gtfs_summary = gtfs.build(routes, lines["features"], stops["features"])
        return SourceResult(
            files={
                "buses/rutas.json": {"metadata": datasets["rutas"].metadata, "rutas": routes},
                "buses/recorridos.json": {
                    "metadata": datasets["recorridos"].metadata,
                    "recorridos": paths,
                },
                "buses/paradas.geojson": stops,
                "buses/lineas.geojson": lines,
                "gtfs/cuenca-buses.zip": gtfs.to_zip(gtfs_files),
            },
            summary={
                "trazados": len(lines["features"]),
                "rutas": len(routes),
                "lineas": len({r["linea"] for r in routes}),
                "lineas_con_recorrido": len(paths),
                "paradas": len(stops["features"]),
                "paradas_descartadas": stops["metadata"]["descartadas"],
                "paradas_ide": stops["metadata"]["ide"]["sumadas"],
                "gtfs": gtfs_summary,
            },
            warnings=self._warnings(lines["metadata"], stops["metadata"]),
        )

    @staticmethod
    def _warnings(*metadata: dict[str, Any]) -> dict[str, str]:
        if not any("ide_sin_respuesta" in part for part in metadata):
            return {}
        return {
            "ide": "El mapa del Municipio (IDE) no responde: las líneas 4 y 27 y parte de las "
            "paradas quedan como estaban"
        }

    def _dataset(self, identifier: str) -> _Dataset:
        package = package_record(self._download, identifier)
        resource = latest_csv(package)
        text = decode(self._download(resource["url"]))
        return _Dataset(package, package_metadata(package, resource), text)

    def _lines(self, routes_package: dict[str, Any], ide: IdeReader) -> dict[str, Any]:
        """The line shapes. They come in a shapefile inside the routes dataset."""
        zip_resource = route_shapes.latest_zip(routes_package)
        features = route_shapes.parse_shapefile(self._download(zip_resource["url"]))
        without_ide = []
        for line in route_shapes.IDE_LINES:
            shapes, responded = ide.line_shapes(line)
            if not responded:
                without_ide.append(line)
            features = route_shapes.replace_lines(features, shapes)
        features, corrected = route_shapes.correct_shapes(features)
        features, joined = self._join_extensions(features)
        metadata = {
            **package_metadata(routes_package, zip_resource),
            "titulo": "Trazado de las líneas de bus y del tranvía",
            "nota": "Trazado publicado por el municipio en septiembre de 2022; algunas líneas "
            "han cambiado desde entonces. Las líneas 4 y 27 se toman de la IDE del Municipio, "
            "que coincide con el recorrido de 2026. Simplificado con 4 m de tolerancia.",
            "ide": route_shapes.IDE_PAGE,
        }
        if without_ide:
            metadata["ide_sin_respuesta"] = without_ide
        metadata["trazados_pendientes"] = route_shapes.PENDING_SHAPES
        if corrected:
            metadata["trazados_corregidos"] = corrected
        if joined:
            metadata["alargues_unidos_por_calles"] = joined
        return {"type": "FeatureCollection", "metadata": metadata, "features": features}

    def _join_extensions(
        self, features: list[dict[str, Any]]
    ) -> tuple[list[dict[str, Any]], list[Any]]:
        """Joins the extensions that do not touch their line along the streets (Morlaco's index).
        Without the index they are published as they come: the page skips the loose ones."""
        try:
            streets = json.loads(self._download(route_shapes.STREETS))
            return route_shapes.join_extensions(features, streets)
        except (OSError, ValueError):
            return features, []

    @staticmethod
    def _stops(dataset: _Dataset, ide: IdeReader) -> dict[str, Any]:
        """The portal's stops and the IDE's."""
        portal, discarded = parse_stops(dataset.text)
        ide_stops, responded = ide.stops()
        # The published IDE stops have no repeats, but the portal may have changed since.
        features, repeated = add_ide_stops(portal["features"], ide_stops)
        added = len(features) - len(portal["features"])
        total = len(features)
        features = merge_repeated_stops(features)
        metadata = {
            **dataset.metadata,
            "descartadas": discarded,
            "unidas": total - len(features),
        }
        if not responded:
            metadata["ide_sin_respuesta"] = True
        metadata["ide"] = {
            "capa": "dahp_movilidad:paradas_bus_total",
            "pagina": route_shapes.IDE_PAGE,
            "sumadas": added,
            "repetidas": repeated,
            "nota": "Paradas de la IDE del Municipio sin una del portal a menos de "
            f"{SAME_STOP_M} m. "
            "La IDE no dice qué líneas paran en cada una.",
        }
        return {"type": "FeatureCollection", "metadata": metadata, "features": features}
