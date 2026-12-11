"""Outlines of the 36 parishes of Cuenca (15 urban, 21 rural), from OpenStreetMap.

The neighbourhood index only has a point for each parish, and the closest centre is often
the one of the parish next door. The outline tells which parish a house really belongs to.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from morlaco.common import SourceResult, clean, decode, strip_accents
from morlaco.sources import overpass
from morlaco.sources.base import Source
from morlaco.sources.streets import simplify

TOLERANCE_METERS = 10.0

# The relation of each parish in OpenStreetMap. They are listed by hand because its tags do not
# tell a parish from a village of one (both admin_level 9), an urban parish from a rural one
# (Ricaurte is tagged as the urban ones) or a parish of Cuenca from one of the next canton, and
# the relations of Hermano Miguel and Machángara have no name. The press tells which is which:
# it puts Las Orquídeas and Av. del Toril in Hermano Miguel, and Los Ángeles, along Av. de los
# Migrantes, in Machángara; all of them fall inside these outlines.
# https://elmercurio.com.ec/cuenca/2026/09/10/parroquia-hermano-miguel-acorralada-delincuencia/
# https://elmercurio.com.ec/?p=1284554
URBAN = {
    3845825: "Bellavista",
    3845812: "Cañaribamba",
    3845847: "El Batán",
    3845816: "El Sagrario",
    3845764: "El Vecino",
    3845817: "Gil Ramírez Dávalos",
    3842960: "Hermano Miguel",
    3845860: "Huayna Cápac",
    3842961: "Machángara",
    3845813: "Monay",
    3845814: "San Blas",
    3845828: "San Sebastián",
    3845848: "Sucre",
    3845815: "Totoracocha",
    3845861: "Yanuncay",
}
RURAL = {
    3693325: "Baños",
    3693326: "Chaucha",
    3693284: "Checa",
    3693285: "Chiquintad",
    3693190: "Cumbe",
    3693191: "El Valle",
    3693131: "Llacao",
    3694807: "Molleturo",
    3693132: "Nulti",
    3693286: "Octavio Cordero Palacios",
    3693192: "Paccha",
    3693193: "Quingeo",
    3842916: "Ricaurte",
    3694808: "San Joaquín",
    3693194: "Santa Ana",
    3693327: "Sayausí",
    3693287: "Sidcay",
    3755369: "Sinincay",
    3693195: "Tarqui",
    3693196: "Turi",
    3693197: "Victoria del Portete",
}

Point = list[float]
Line = list[Point]


@dataclass(frozen=True)
class Parish:
    name: str
    kind: str


PARISHES = {
    **{relation: Parish(name, "urbana") for relation, name in URBAN.items()},
    **{relation: Parish(name, "rural") for relation, name in RURAL.items()},
}
QUERY = f"[out:json][timeout:150];relation(id:{','.join(map(str, sorted(PARISHES)))});out geom;"


def _borders(relation: dict[str, Any], name: str) -> list[Line]:
    """The stretches of border of a parish, simplified.

    Each stretch is simplified on its own: the two parishes that share it get exactly the same
    points, so no house is left in a gap between them or inside both."""
    borders = []
    for member in relation.get("members", []):
        if member.get("type") != "way":
            continue
        if member.get("role") not in ("outer", ""):
            raise ValueError(f"{name}: tramo de límite con un papel que no se entiende")
        points = member.get("geometry") or []
        if len(points) < 2 or None in points:
            raise ValueError(f"{name}: tramo de límite sin geometría")
        line = simplify([[p["lon"], p["lat"]] for p in points], TOLERANCE_METERS)
        borders.append([[round(lon, 5), round(lat, 5)] for lon, lat in line])
    return borders


def join_rings(borders: list[Line], name: str) -> list[Line]:
    """Joins the stretches end to end into closed rings."""
    pending = list(borders)
    rings = []
    while pending:
        ring = list(pending.pop(0))
        while ring[0] != ring[-1]:
            for i, line in enumerate(pending):
                if ring[-1] in (line[0], line[-1]):
                    pending.pop(i)
                    ring += (line if line[0] == ring[-1] else line[::-1])[1:]
                    break
            else:
                raise ValueError(f"{name}: el contorno no se cierra")
        rings.append(_counterclockwise(ring))
    if not rings:
        raise ValueError(f"{name}: sin contorno")
    return rings


def _counterclockwise(ring: Line) -> Line:
    """The direction GeoJSON asks of an outer ring."""
    doubled_area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:], strict=False))
    return ring if doubled_area > 0 else ring[::-1]


def _same_name(a: str, b: str) -> bool:
    return strip_accents(a).lower() == strip_accents(b).lower()


def _feature(relation: dict[str, Any], parish: Parish) -> dict[str, Any]:
    name = clean(relation.get("tags", {}).get("name"))
    if name and not _same_name(name, parish.name):
        raise ValueError(f"{parish.name}: en OpenStreetMap ahora se llama {name}")
    rings = join_rings(_borders(relation, parish.name), parish.name)
    if len(rings) == 1:
        geometry = {"type": "Polygon", "coordinates": rings}
    else:
        geometry = {"type": "MultiPolygon", "coordinates": [[ring] for ring in rings]}
    return {
        "type": "Feature",
        "properties": {"nombre": parish.name, "tipo": parish.kind},
        "geometry": geometry,
    }


def parse_parishes(content: bytes) -> dict[str, Any]:
    """The outline of every parish; with one missing nothing is published: a house there would
    seem to belong to none."""
    elements = json.loads(decode(content)).get("elements", [])
    relations = {e["id"]: e for e in elements if e.get("type") == "relation"}
    missing = [parish.name for id_, parish in PARISHES.items() if id_ not in relations]
    if missing:
        raise ValueError(f"OpenStreetMap no devolvió estas parroquias: {', '.join(missing)}")
    features = [_feature(relations[id_], parish) for id_, parish in PARISHES.items()]
    return {
        "type": "FeatureCollection",
        "metadata": {
            "titulo": "Contornos de las parroquias de Cuenca",
            "fuente": "OpenStreetMap, vía la API Overpass",
            "atribucion": "© colaboradores de OpenStreetMap",
            "licencia": "Open Database License (ODbL) 1.0",
            "nota": "Las 15 parroquias urbanas y las 21 rurales del cantón. Contorno simplificado "
            f"con una tolerancia de {TOLERANCE_METERS:g} m; las vecinas comparten el mismo borde. "
            "Lo dibuja la comunidad: no es el límite legal.",
        },
        "features": sorted(
            features, key=lambda f: strip_accents(f["properties"]["nombre"]).lower()
        ),
    }


class ParishesSource(Source):
    """The outlines of the parishes of Cuenca."""

    key = "parroquias"

    def fetch(self) -> SourceResult:
        parishes = parse_parishes(overpass.run_query(QUERY, self._download))
        kinds = [f["properties"]["tipo"] for f in parishes["features"]]
        return SourceResult(
            files={"ciudad/parroquias.geojson": parishes},
            summary={"urbanas": kinds.count("urbana"), "rurales": kinds.count("rural")},
        )
