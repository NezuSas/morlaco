"""Stations and path of the Cuenca tram.

The tram's website (tranvia.cuenca.gob.ec) reads a public API with the stations of each
direction, their coordinates and their order. In the Historic Centre each direction has
different stops (along Gran Colombia towards Río Tarqui and along Mariscal Lamar towards
Parque Industrial), so a station is identified by its code and its coordinates.

The order in each direction is stored too: the path is built from it (the one the city
publishes is incomplete). The path follows OpenStreetMap's rails from station to station, on
the track of each direction; if that download fails, the page joins the stations with
straight lines.

The live times on the website are not used: they come through an undocumented channel. The
published frequency (every 8 minutes on weekdays, 15 at weekends) lives in
datos/manual/transporte.json.
"""

from __future__ import annotations

import heapq
import json
import math
from typing import Any

from morlaco.common import SourceResult, decode, proper_name
from morlaco.sources import overpass
from morlaco.sources.base import Source
from morlaco.sources.streets import simplify

PAGE = "https://tranvia.cuenca.gob.ec/"
API = "https://tranvia.cuenca.gob.ec/apishopping/api/estaciones?filter%5Border%5D=orden%20ASC"
# NS goes towards Río Tarqui (south-west) and SN towards Parque Industrial (north-east).
DIRECTIONS = {"NS": "Río Tarqui", "SN": "Parque Industrial"}
BOX = (-79.10, -2.98, -78.92, -2.82)  # west, south, east, north
RAILS_QUERY = (
    "[out:json][timeout:90];"
    f'way["railway"="tram"]({BOX[1]},{BOX[0]},{BOX[3]},{BOX[2]});'
    "out tags geom;"
)
_MIN_STATIONS = 10
# How much more it costs to run the wrong way along a track: done only if there is no other way.
_WRONG_WAY = 6
# Rail nodes within this distance of a station are candidates to be its platform.
_PLATFORM_RADIUS_M = 35
_MAX_PLATFORMS = 8
# How much each metre between the station and its platform counts.
_PLATFORM_WEIGHT = 3

Node = tuple[float, float]


def _in_city(lon: float, lat: float) -> bool:
    return BOX[0] <= lon <= BOX[2] and BOX[1] <= lat <= BOX[3]


def _station_feature(row: dict[str, Any], lon: float, lat: float) -> dict[str, Any]:
    return {
        "type": "Feature",
        "properties": {
            "id": row["id_est"],
            "nombre": proper_name(row.get("nombre") or row["id_est"]),
            "hacia": [],
            "orden": {},
        },
        "geometry": {"type": "Point", "coordinates": [round(lon, 5), round(lat, 5)]},
    }


def parse_stations(content: bytes) -> dict[str, Any]:
    """The stations as GeoJSON, one per code and place, with the directions that stop there."""
    rows = json.loads(decode(content))
    if not isinstance(rows, list):
        raise ValueError("La API del tranvía no devolvió una lista")
    stations: dict[tuple[str, float, float], dict[str, Any]] = {}
    for row in rows:
        toward = DIRECTIONS.get(row.get("est_sentido"))
        if toward is None:  # "PA" is the depot
            continue
        lat, lon = float(row["est_latitud"]), float(row["est_longitud"])
        if not _in_city(lon, lat):
            continue
        key = (row["id_est"], round(lat, 4), round(lon, 4))
        station = stations.setdefault(key, _station_feature(row, lon, lat))["properties"]
        if toward not in station["hacia"]:
            station["hacia"].append(toward)
        if isinstance(row.get("orden"), int):
            station["orden"][toward] = row["orden"]
    if len(stations) < _MIN_STATIONS:
        raise ValueError(f"La API del tranvía devolvió solo {len(stations)} estaciones")
    return {
        "type": "FeatureCollection",
        "metadata": {
            "titulo": "Estaciones del Tranvía de Cuenca",
            "fuente": "Tranvía de Cuenca (GAD Municipal)",
            "pagina": PAGE,
            "datos": API,
            "nota": "hacia indica en qué sentido para el tranvía en esa estación; orden, su "
            "lugar en el recorrido de cada sentido (1 es la primera).",
        },
        "features": list(stations.values()),
    }


def _meters(a: Node, b: Node) -> float:
    return math.hypot(
        (b[0] - a[0]) * math.cos(math.radians(a[1])) * 111_320, (b[1] - a[1]) * 110_540
    )


class RailNetwork:
    """The rails as a directed graph: each track runs in the direction it is drawn."""

    def __init__(self, overpass_content: bytes) -> None:
        self._graph: dict[Node, list[tuple[Node, float]]] = {}
        for road in json.loads(decode(overpass_content)).get("elements", []):
            if road.get("tags", {}).get("service") in {"yard", "siding"}:  # the depot
                continue
            self._add_track(road.get("geometry") or [])

    def _add_track(self, geometry: list[dict[str, float]]) -> None:
        points = [(round(p["lon"], 6), round(p["lat"], 6)) for p in geometry]
        for a, b in zip(points, points[1:], strict=False):
            meters = _meters(a, b)
            self._graph.setdefault(a, []).append((b, meters))
            self._graph.setdefault(b, []).append((a, meters * _WRONG_WAY))

    def path_through(self, stops: list[Node]) -> list[list[float]]:
        """The path along the rails that visits the stations in order.

        Each station has two tracks beside it (one per direction): the nearby nodes of both are
        tried and the shortest chain from end to end stays, which is the right direction's.
        Returns [] if a station has no rail or no path."""
        # For each platform of each station: (accumulated cost, previous platform, trail).
        first_step: dict[Node, tuple] = {
            node: (_meters(node, stops[0]) * _PLATFORM_WEIGHT, None, [node])
            for node in self._platforms(stops[0])
        }
        steps = [first_step]
        for stop in stops[1:]:
            step = self._advance(steps[-1], stop)
            if not step:
                return []
            steps.append(step)
        return self._join(steps) if first_step else []

    def _platforms(self, station: Node) -> list[Node]:
        nearby = (n for n in self._graph if _meters(n, station) <= _PLATFORM_RADIUS_M)
        return sorted(nearby, key=lambda n: _meters(n, station))[:_MAX_PLATFORMS]

    def _advance(self, previous_step: dict[Node, tuple], stop: Node) -> dict[Node, tuple]:
        """The cheapest way to reach each platform of a stop from those of the previous stop."""
        step: dict[Node, tuple] = {}
        platforms = self._platforms(stop)
        for origin, (origin_cost, _, _) in previous_step.items():
            costs, came_from = self._costs_from(origin)
            for platform in platforms:
                if platform not in costs:
                    continue
                total = origin_cost + costs[platform] + _meters(platform, stop) * _PLATFORM_WEIGHT
                if platform not in step or total < step[platform][0]:
                    trail = [platform]
                    while trail[-1] != origin:
                        trail.append(came_from[trail[-1]])
                    step[platform] = (total, origin, trail[::-1])
        return step

    def _costs_from(self, origin: Node) -> tuple[dict[Node, float], dict[Node, Node]]:
        """The lowest cost from `origin` to each node, and where it comes from (Dijkstra)."""
        costs = {origin: 0.0}
        came_from: dict[Node, Node] = {}
        queue = [(0.0, origin)]
        while queue:
            cost, node = heapq.heappop(queue)
            if cost > costs.get(node, math.inf):
                continue
            for neighbor, meters in self._graph[node]:
                if cost + meters < costs.get(neighbor, math.inf):
                    costs[neighbor] = cost + meters
                    came_from[neighbor] = node
                    heapq.heappush(queue, (cost + meters, neighbor))
        return costs, came_from

    @staticmethod
    def _join(steps: list[dict[Node, tuple]]) -> list[list[float]]:
        """The whole line, walking back from the cheapest platform of the last station."""
        node = min(steps[-1], key=lambda n: steps[-1][n][0])
        trails = []
        for step in reversed(steps[1:]):
            _, previous, trail = step[node]
            trails.append(trail)
            node = previous
        line = [list(trails[-1][0])]
        for trail in reversed(trails):
            line.extend(list(p) for p in trail[1:])
        return line


def _path_feature(
    stations: dict[str, Any], rails: RailNetwork, direction: str, toward: str
) -> dict[str, Any]:
    in_order = sorted(
        (s for s in stations["features"] if toward in s["properties"]["orden"]),
        key=lambda s: s["properties"]["orden"][toward],
    )
    line = rails.path_through([tuple(s["geometry"]["coordinates"]) for s in in_order])
    if len(line) < 2:
        raise ValueError(f"No se pudo armar el recorrido del tranvía hacia {toward}")
    meters = sum(_meters(tuple(a), tuple(b)) for a, b in zip(line, line[1:], strict=False))
    coordinates = [[round(lon, 5), round(lat, 5)] for lon, lat in simplify(line, 2.0)]
    return {
        "type": "Feature",
        "properties": {
            "linea": "Tranvía",
            "tipo": "tranvia",
            "sentido": direction,
            "hacia": toward,
            "longitud_km": round(meters / 1000, 3),
        },
        "geometry": {"type": "LineString", "coordinates": coordinates},
    }


def parse_path(stations: dict[str, Any], rails_content: bytes) -> dict[str, Any]:
    """The path of each direction along the rails, as two LineStrings."""
    rails = RailNetwork(rails_content)
    return {
        "type": "FeatureCollection",
        "metadata": {
            "titulo": "Recorrido del Tranvía de Cuenca",
            "fuente": "OpenStreetMap (rieles) y Tranvía de Cuenca (orden de las estaciones)",
            "atribucion": "© colaboradores de OpenStreetMap",
            "licencia": "Open Database License (ODbL) 1.0",
            "nota": "El camino por los rieles que une las estaciones de cada sentido, en orden.",
        },
        "features": [
            _path_feature(stations, rails, "ida", "Parque Industrial"),
            _path_feature(stations, rails, "retorno", "Río Tarqui"),
        ],
    }


class TramSource(Source):
    """The tram's stations and, when OpenStreetMap answers, its path along the rails."""

    key = "tranvia"

    def fetch(self) -> SourceResult:
        stations = parse_stations(self._download(API))
        files: dict[str, Any] = {"buses/tranvia.geojson": stations}
        summary: dict[str, Any] = {"estaciones": len(stations["features"])}
        path = self._path(stations)
        if path:
            files["buses/tranvia-recorrido.geojson"] = path
            summary["recorrido_km"] = sum(f["properties"]["longitud_km"] for f in path["features"])
        return SourceResult(files=files, summary=summary)

    def _path(self, stations: dict[str, Any]) -> dict[str, Any] | None:
        """The path is a bonus: if OpenStreetMap does not answer, the stations are published
        anyway and the previous path stays as it was."""
        try:
            return parse_path(stations, overpass.run_query(RAILS_QUERY, self._download))
        except Exception:  # any network or data failure: it is not essential
            return None
