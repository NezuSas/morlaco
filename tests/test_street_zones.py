import json

from morlaco.street_zones import StreetZones, street_zones_json


def _zone(number, west, east):
    ring = [[west, -2.91], [east, -2.91], [east, -2.89], [west, -2.89], [west, -2.91]]
    return {
        "properties": {"zona": number, "dias": ["lunes"], "nombre": f"Zona {number}"},
        "geometry": {"type": "Polygon", "coordinates": [ring]},
    }


def _street(name, *points):
    return {
        "properties": {"nombre": name, "otros_nombres": []},
        "geometry": {"type": "MultiLineString", "coordinates": [[list(p) for p in points]]},
    }


# Two zones with a gap of some 22 m between them.
ZONES = [_zone(2, -78.9998, -78.98), _zone(1, -79.02, -79.0)]
LONG = _street("Larga", (-79.01, -2.9), (-78.99, -2.9))


def _find(streets, name):
    return next(entry for entry in StreetZones(streets, ZONES).build() if entry["n"] == name)


def test_a_street_inside_a_zone():
    assert _find([_street("Corta", (-79.01, -2.9), (-79.009, -2.9))], "Corta") == {
        "n": "Corta",
        "z": [1],
    }


def test_a_street_through_two_zones_says_which_one_each_cross_street_is_in():
    west = _street("Oeste", (-79.005, -2.901), (-79.005, -2.899))
    east = _street("Este", (-78.995, -2.901), (-78.995, -2.899))
    entry = _find([LONG, west, east], "Larga")
    assert entry["z"] == [1, 2]
    assert entry["c"] == {"Este": [2], "Oeste": [1]}


def test_a_street_along_the_gap_between_two_zones_counts_in_both():
    assert _find([_street("Borde", (-78.9999, -2.905), (-78.9999, -2.9))], "Borde")["z"] == [1, 2]


def test_a_street_that_barely_touches_a_zone_does_not_count_in_it():
    assert _find([_street("Casi", (-79.01, -2.9), (-79.0002, -2.9))], "Casi")["z"] == [1]


def test_a_street_outside_every_zone():
    assert _find([_street("Lejos", (-79.1, -2.9), (-79.09, -2.9))], "Lejos")["z"] == [0]


def test_a_street_without_a_name_is_left_out():
    assert StreetZones([_street("S/N", (-79.01, -2.9), (-79.009, -2.9))], ZONES).build() == []


def test_the_file_carries_the_schedules_and_the_rural_rule():
    file = json.loads(street_zones_json([LONG], ZONES, {"es": "Regla"}))
    assert file["zonas"][0] == {"zona": 1, "dias": ["lunes"]}
    assert file["rural"] == {"es": "Regla"}
    assert [street["n"] for street in file["calles"]] == ["Larga"]
