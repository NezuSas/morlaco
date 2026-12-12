import json
from pathlib import Path

import pytest

from morlaco.common import proper_name
from morlaco.sources import streets
from morlaco.typos import fix_typos

DATA = Path(__file__).parent.parent / "datos"


def test_known_mistakes_are_corrected():
    assert fix_typos("San Martin de Ricaute") == "San Martín de Ricaurte"
    assert proper_name("AV. ABERALDO J. ANDRADE Y PUCARA") == "Av. Abelardo J. Andrade y Pucará"
    tags = {"amenity": "hospital", "name": "Hospital Munipal MEDISOL"}
    element = {"type": "node", "id": 1, "lat": -2.9, "lon": -79.0, "tags": tags}
    health = streets.parse_health(json.dumps({"elements": [element]}).encode())
    assert health["lugares"][0]["nombre"] == "Hospital Municipal MEDISOL"
    element["tags"] = {"amenity": "pharmacy", "name": "Famacia MM"}
    pharmacies = streets.parse_pharmacies(json.dumps({"elements": [element]}).encode())
    assert pharmacies["farmacias"][0]["nombre"] == "Farmacia MM"


def test_a_street_written_two_ways_comes_out_as_one():
    def road(way_id, name, lon):
        geometry = [{"lat": -2.89, "lon": lon}, {"lat": -2.89, "lon": lon + 0.001}]
        tags = {"highway": "primary", "name": name}
        return {"type": "way", "id": way_id, "tags": tags, "geometry": geometry}

    roads = [road(1, "Avenida Ordoñez Lasso", -79.03), road(2, "Avenida Ordoñez Lazo", -79.02)]
    data = streets.parse_overpass(json.dumps({"elements": roads}).encode())
    (street,) = data["features"]
    assert street["properties"]["nombre"] == "Avenida Ordoñez Lasso"
    assert street["properties"]["otros_nombres"] == []
    assert len(street["geometry"]["coordinates"]) == 2


@pytest.mark.parametrize("name", ["Farmacias Cuxibamba", "Farmacia MM", "Famaciales", "Av. Loja"])
def test_the_rest_is_left_alone(name):
    assert fix_typos(name) == name


@pytest.mark.data
@pytest.mark.parametrize(
    "file",
    [
        "calles/calles.geojson",
        "ciudad/barrios.json",
        "ciudad/cerca.geojson",
        "ciudad/farmacias.json",
        "ciudad/recargas.geojson",
        "ciudad/salud.json",
        "buses/paradas.geojson",
    ],
)
def test_no_published_name_has_a_known_mistake(file):
    data = json.loads((DATA / file).read_text(encoding="utf-8"))
    entries = data.get("features") or data.get("barrios") or data.get("lugares")
    for entry in entries or data["farmacias"]:
        name = entry.get("properties", entry).get("nombre") or ""
        assert fix_typos(name) == name
