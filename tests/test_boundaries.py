"""Checks that data with coordinates falls in Cuenca, so no stray point gets published."""

import json
from pathlib import Path

import pytest

DATA = Path(__file__).parent.parent / "datos"
pytestmark = pytest.mark.data
# The city and its parishes, with some margin.
SOUTH, WEST, NORTH, EAST = -3.14, -79.22, -2.72, -78.8


def _points(coordinates):
    if isinstance(coordinates[0], (int, float)):
        yield coordinates
    else:
        for part in coordinates:
            yield from _points(part)


@pytest.mark.parametrize(
    "file",
    [
        "recoleccion/zonas.geojson",
        "buses/paradas.geojson",
        "buses/lineas.geojson",
        "buses/tranvia.geojson",
        "ciudad/cerca.geojson",
        "movilidad/bicicletas.geojson",
        "movilidad/ciclovias.geojson",
        "movilidad/carga.geojson",
    ],
)
def test_published_data_falls_inside_cuenca(file):
    data = json.loads((DATA / file).read_text(encoding="utf-8"))
    assert data["features"]
    for element in data["features"]:
        if not element.get("geometry"):
            continue
        for lon, lat, *_ in _points(element["geometry"]["coordinates"]):
            assert WEST < lon < EAST and SOUTH < lat < NORTH, f"{file}: {lon},{lat}"
