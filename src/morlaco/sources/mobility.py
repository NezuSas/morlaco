"""BiciPública stations, bike lanes and electric charging points, from OpenStreetMap.

The city portal publishes these layers, but the current versions come as RAR files (which
need a separate program to open) and the charging points only as a link to an external map.
OpenStreetMap has all three, with the name and capacity of every BiciCuenca station and
whether each charging point is public or for customers only.
"""

from __future__ import annotations

import json
from typing import Any

from morlaco.common import SourceResult, clean, decode
from morlaco.sources import overpass
from morlaco.sources.base import Source
from morlaco.sources.streets import BOX, simplify

_BOX = f"({BOX[0]},{BOX[1]},{BOX[2]},{BOX[3]})"
QUERY = (
    "[out:json][timeout:150];"
    f'(nwr["amenity"="bicycle_rental"]{_BOX};nwr["amenity"="charging_station"]{_BOX};)->.puntos;'
    ".puntos out center tags;"
    f'(way["highway"="cycleway"]{_BOX};'
    f'way["cycleway"~"^(lane|track|separate)$"]{_BOX};'
    f'way["cycleway:both"~"^(lane|track|separate)$"]{_BOX};'
    f'way["cycleway:right"~"^(lane|track|separate)$"]{_BOX};'
    f'way["cycleway:left"~"^(lane|track|separate)$"]{_BOX};)->.ciclo;'
    ".ciclo out tags geom;"
)
METADATA = {
    "fuente": "OpenStreetMap, vía la API Overpass",
    "atribucion": "© colaboradores de OpenStreetMap",
    "licencia": "Open Database License (ODbL) 1.0",
}
# OpenStreetMap "access" -> published value: "yes" or empty is public.
_ACCESS = {
    "": "publico",
    "yes": "publico",
    "public": "publico",
    "permissive": "publico",
    "customers": "clientes",
    "private": "privado",
}
_CYCLEWAY_TAGS = ("cycleway", "cycleway:both", "cycleway:right", "cycleway:left")


def _point(element: dict[str, Any]) -> list[float] | None:
    if "lat" in element and "lon" in element:
        return [round(element["lon"], 6), round(element["lat"], 6)]
    center = element.get("center")
    if center:
        return [round(center["lon"], 6), round(center["lat"], 6)]
    return None


def _integer(text: Any) -> int | None:
    try:
        return int(str(text).strip())
    except (TypeError, ValueError):
        return None


def _bike_station(tags: dict[str, str]) -> dict[str, Any]:
    return {
        "nombre": clean(tags.get("name")) or "Estación de BiciPública",
        "red": clean(tags.get("network")) or None,
        "capacidad": _integer(tags.get("capacity")),
    }


def _charging_point(tags: dict[str, str]) -> dict[str, Any]:
    access = clean(tags.get("access"))
    operator_name = clean(tags.get("operator"))
    connectors = sorted(
        key.removeprefix("socket:")
        for key, value in tags.items()
        if key.startswith("socket:") and key.count(":") == 1 and value not in ("no", "0")
    )
    return {
        "nombre": clean(tags.get("name")) or operator_name or "Punto de carga",
        "operador": operator_name or None,
        "acceso": _ACCESS.get(access, access),
        "conectores": connectors,
    }


def _bike_lane_kind(tags: dict[str, str]) -> str:
    """'separada' (own path or protected lane) or 'carril' (painted on the road)."""
    if tags.get("highway") == "cycleway":
        return "separada"
    values = {tags.get(k, "") for k in _CYCLEWAY_TAGS}
    return "separada" if values & {"track", "separate"} else "carril"


def _point_feature(element: dict[str, Any], properties: dict[str, Any]) -> dict[str, Any] | None:
    point = _point(element)
    if not point:
        return None
    return {
        "type": "Feature",
        "properties": {"id": f"{element['type']}/{element['id']}", **properties},
        "geometry": {"type": "Point", "coordinates": point},
    }


def _bike_lane(element: dict[str, Any]) -> dict[str, Any] | None:
    geometry = element.get("geometry") or []
    if element.get("type") != "way" or len(geometry) < 2:
        return None
    tags = element.get("tags", {})
    line = [[round(p["lon"], 5), round(p["lat"], 5)] for p in geometry]
    return {
        "type": "Feature",
        "properties": {
            "id": f"way/{element['id']}",
            "nombre": clean(tags.get("name")) or None,
            "tipo": _bike_lane_kind(tags),
        },
        "geometry": {"type": "LineString", "coordinates": simplify(line)},
    }


def _collection(title: str, features: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "type": "FeatureCollection",
        "metadata": {"titulo": title, **METADATA},
        "features": sorted(features, key=lambda f: f["properties"]["id"]),
    }


def parse_overpass(content: bytes) -> dict[str, dict[str, Any]]:
    """The three layers, each as a FeatureCollection."""
    bikes, charging, bike_lanes = [], [], []
    for element in json.loads(decode(content)).get("elements", []):
        tags = element.get("tags", {})
        amenity = tags.get("amenity")
        if amenity == "bicycle_rental":
            layer, feature = bikes, _point_feature(element, _bike_station(tags))
        elif amenity == "charging_station":
            layer, feature = charging, _point_feature(element, _charging_point(tags))
        else:
            layer, feature = bike_lanes, _bike_lane(element)
        if feature:
            layer.append(feature)
    if not (bikes or charging or bike_lanes):
        raise ValueError("Overpass no devolvió ninguna capa de movilidad")
    return {
        "bicicletas": _collection("Estaciones de bicicleta pública (BiciCuenca)", bikes),
        "carga": _collection("Puntos de carga para autos eléctricos", charging),
        "ciclovias": _collection("Ciclovías y carriles para bicicleta", bike_lanes),
    }


class MobilitySource(Source):
    """Public bikes, bike lanes and charging points."""

    key = "movilidad"

    def fetch(self) -> SourceResult:
        layers = parse_overpass(overpass.run_query(QUERY, self._download))
        return SourceResult(
            files={f"movilidad/{name}.geojson": layer for name, layer in layers.items()},
            summary={name: len(layer["features"]) for name, layer in layers.items()},
        )
