import json
from urllib.parse import parse_qs, urlparse

from morlaco.sources import mobility

OVERPASS = json.dumps(
    {
        "elements": [
            {
                "type": "node",
                "id": 1,
                "lat": -2.8973,
                "lon": -79.0045,
                "tags": {
                    "amenity": "bicycle_rental",
                    "name": "7. Parque Calderón",
                    "network": "BiciCuenca",
                    "capacity": "20",
                },
            },
            {
                "type": "way",
                "id": 2,
                "center": {"lat": -2.91, "lon": -79.01},
                "tags": {
                    "amenity": "charging_station",
                    "operator": "BYD Cuenca",
                    "access": "customers",
                    "socket:type2": "2",
                },
            },
            {
                "type": "node",
                "id": 3,
                "lat": -2.9,
                "lon": -79.0,
                "tags": {"amenity": "charging_station"},
            },
            {"type": "node", "id": 4, "tags": {"amenity": "bicycle_rental"}},
            {
                "type": "way",
                "id": 5,
                "tags": {"highway": "cycleway", "name": "Ciclovía del Tomebamba"},
                "geometry": [{"lat": -2.9, "lon": -79.01}, {"lat": -2.9, "lon": -79.0}],
            },
            {
                "type": "way",
                "id": 6,
                "tags": {"highway": "secondary", "cycleway:right": "lane"},
                "geometry": [{"lat": -2.91, "lon": -79.01}, {"lat": -2.91, "lon": -79.0}],
            },
        ]
    }
).encode()


def test_parse_overpass_splits_the_three_layers():
    layers = mobility.parse_overpass(OVERPASS)
    (station,) = layers["bicicletas"]["features"]
    assert station["properties"] == {
        "id": "node/1",
        "nombre": "7. Parque Calderón",
        "red": "BiciCuenca",
        "capacidad": 20,
    }
    assert station["geometry"]["coordinates"] == [-79.0045, -2.8973]

    charging = {c["properties"]["id"]: c for c in layers["carga"]["features"]}
    byd = charging["way/2"]["properties"]
    assert (byd["nombre"], byd["acceso"], byd["conectores"]) == (
        "BYD Cuenca",
        "clientes",
        ["type2"],
    )
    assert charging["way/2"]["geometry"]["coordinates"] == [-79.01, -2.91]  # centre of the area
    assert charging["node/3"]["properties"]["acceso"] == "publico"

    kinds = {
        c["properties"]["id"]: c["properties"]["tipo"] for c in layers["ciclovias"]["features"]
    }
    assert kinds == {"way/5": "separada", "way/6": "carril"}
    assert layers["ciclovias"]["metadata"]["licencia"].startswith("Open Database License")


def test_fetch_queries_overpass_and_writes_three_files():
    requested = []

    def fake(url):
        requested.append(url)
        return OVERPASS

    result = mobility.MobilitySource(fake).fetch()
    query = parse_qs(urlparse(requested[0]).query)["data"][0]
    assert "bicycle_rental" in query and "charging_station" in query and "cycleway" in query
    assert sorted(result.files) == [
        "movilidad/bicicletas.geojson",
        "movilidad/carga.geojson",
        "movilidad/ciclovias.geojson",
    ]
    assert result.summary == {"bicicletas": 1, "carga": 2, "ciclovias": 2}
