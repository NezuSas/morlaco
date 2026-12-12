import json

import pytest

from morlaco.sources import tram


def row(code, direction, lat, lon, name, order=None):
    return {
        "orden": order,
        "id_est": code,
        "est_sentido": direction,
        "est_latitud": lat,
        "est_longitud": lon,
        "nombre": name,
    }


ROWS = [
    row("RTA", "SN", -2.91965, -79.03882, "Río Tarqui"),
    row("RTA", "NS", -2.91965, -79.039, "Río Tarqui"),
    row("ESA", "SN", -2.9144, -79.0375, "EL Salado", 2),
    row("ESA", "NS", -2.9144, -79.0375, "EL Salado", 18),
    row("SAN", "NS", -2.89481, -78.99994, "Gaspar Sangurima"),
    row("HMI", "SN", -2.8964, -79.00233, "Hermano Miguel"),
    row("OLA", "NS", -2.89173, -79.02465, "Ordonez Lazo"),
    row("PAT", "PA", -2.9034, -79.0265, "Patio Taller"),
] + [row(f"X{i}", "NS", -2.89 - i / 1000, -79.0, f"Estación {i}") for i in range(6)]


def test_parse_stations_merges_both_directions():
    data = tram.parse_stations(json.dumps(ROWS).encode())
    by_id = {}
    for f in data["features"]:
        by_id.setdefault(f["properties"]["id"], []).append(f)
    assert "PAT" not in by_id  # the depot is not a station
    # Same station and place in both directions: a single one, with both destinations.
    (salado,) = by_id["ESA"]
    assert salado["properties"] == {
        "id": "ESA",
        "nombre": "El Salado",
        "hacia": ["Parque Industrial", "Río Tarqui"],
        # Its place in each direction's path, to join the stations in order.
        "orden": {"Parque Industrial": 2, "Río Tarqui": 18},
    }
    assert salado["geometry"]["coordinates"] == [-79.0375, -2.9144]
    # Río Tarqui has one platform per direction, a few metres apart: two points.
    assert len(by_id["RTA"]) == 2
    assert by_id["HMI"][0]["properties"]["hacia"] == ["Parque Industrial"]
    assert by_id["HMI"][0]["properties"]["orden"] == {}  # the API did not bring it
    assert by_id["OLA"][0]["properties"]["nombre"] == "Ordóñez Lasso"


def test_parse_stations_rejects_odd_responses():
    with pytest.raises(ValueError):
        tram.parse_stations(b'{"error": "x"}')
    with pytest.raises(ValueError):
        tram.parse_stations(json.dumps(ROWS[:3]).encode())


def rail(*points, **tags):
    return {
        "type": "way",
        "tags": {"railway": "tram", **tags},
        "geometry": [{"lon": lon, "lat": lat} for lon, lat in points],
    }


# Two parallel tracks, one per direction (about 11 m apart), and a branch to the depot.
RAILS = json.dumps(
    {
        "elements": [
            rail((-79.03, -2.9), (-79.02, -2.9), (-79.02, -2.89), (-79.01, -2.89)),  # eastbound
            rail((-79.01, -2.8901), (-79.02, -2.8901), (-79.0201, -2.9001), (-79.03, -2.9001)),
            rail((-79.02, -2.9), (-79.02, -2.95), service="yard"),
        ]
    }
).encode()


def station(code, lon, lat, **order):
    return {
        "type": "Feature",
        "properties": {"id": code, "nombre": code, "hacia": list(order), "orden": order},
        "geometry": {"type": "Point", "coordinates": [lon, lat]},
    }


STATIONS = {
    "features": [
        station("A", -79.03, -2.90005, **{"Parque Industrial": 1, "Río Tarqui": 2}),
        station("B", -79.01, -2.89005, **{"Parque Industrial": 2, "Río Tarqui": 1}),
    ]
}


def test_path_follows_the_rails_on_each_direction_track():
    data = tram.parse_path(STATIONS, RAILS)
    outbound, inbound = data["features"]
    assert (outbound["properties"]["sentido"], outbound["properties"]["hacia"]) == (
        "ida",
        "Parque Industrial",
    )
    assert inbound["properties"]["hacia"] == "Río Tarqui"
    # It turns at the corner instead of cutting across: about 3.3 km, not 2.5 km straight.
    assert 3.2 < outbound["properties"]["longitud_km"] < 3.4
    assert [-79.02, -2.9] in outbound["geometry"]["coordinates"]
    # Each direction runs on its track (the inbound one 11 m south) and skips the depot.
    assert all(lat in (-2.9, -2.89) for _, lat in outbound["geometry"]["coordinates"])
    assert all(lat in (-2.8901, -2.9001) for _, lat in inbound["geometry"]["coordinates"])
    assert inbound["geometry"]["coordinates"][0] == [-79.01, -2.8901]


def test_path_fails_when_a_station_has_no_rail_nearby():
    far = {
        "features": [
            *STATIONS["features"][:1],
            station("C", -78.95, -2.85, **{"Parque Industrial": 2, "Río Tarqui": 1}),
        ]
    }
    with pytest.raises(ValueError):
        tram.parse_path(far, RAILS)


def test_fetch_publishes_the_stations_even_without_rails():
    def without_rails(url):
        if "overpass" in url:
            raise OSError("sin respuesta")
        return json.dumps(ROWS).encode()

    result = tram.TramSource(without_rails).fetch()
    assert list(result.files) == ["buses/tranvia.geojson"]
