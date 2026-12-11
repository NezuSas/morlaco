import json
from urllib.parse import parse_qs, urlparse

from morlaco.sources import streets


def road(name, kind, points, **extra):
    return {
        "type": "way",
        "tags": {"highway": kind, "name": name, **extra},
        "geometry": [{"lon": lon, "lat": lat} for lon, lat in points],
    }


OVERPASS = json.dumps(
    {
        "elements": [
            road("Benigno Malo", "residential", [(-79.0050, -2.8960), (-79.0040, -2.8980)]),
            road(
                "Simón Bolívar",
                "tertiary",
                [(-79.0060, -2.8970), (-79.0030, -2.8970)],
                alt_name="Calle Bolívar",
            ),
            road("Simón Bolívar", "residential", [(-79.0030, -2.8970), (-79.0010, -2.8970)]),
            road("Escalinata", "steps", [(-79.0, -2.9), (-79.001, -2.9)]),
            road("Sin geometría", "residential", [(-79.0, -2.9)]),
        ]
    }
).encode()


def test_simplify_removes_nearly_aligned_points():
    # The middle point is ~1 m off the straight line: with 4 m of tolerance it goes.
    line = [[-79.0, -2.9], [-78.99950, -2.90001], [-78.999, -2.9]]
    assert streets.simplify(line) == [[-79.0, -2.9], [-78.999, -2.9]]
    # A real corner (about 100 m) stays.
    corner = [[-79.0, -2.9], [-78.999, -2.9], [-78.999, -2.899]]
    assert streets.simplify(corner) == corner


def test_parse_overpass_groups_by_name_and_filters():
    collection = streets.parse_overpass(OVERPASS)
    names = [f["properties"]["nombre"] for f in collection["features"]]
    assert names == ["Benigno Malo", "Simón Bolívar"]

    bolivar = collection["features"][1]
    assert bolivar["geometry"]["type"] == "MultiLineString"
    assert len(bolivar["geometry"]["coordinates"]) == 2
    # It takes the most important kind of its stretches and keeps the alternative names.
    assert bolivar["properties"]["tipo"] == "tertiary"
    assert bolivar["properties"]["rango"] == 5
    assert bolivar["properties"]["otros_nombres"] == ["Calle Bolívar"]
    assert collection["metadata"]["licencia"].startswith("Open Database License")


def test_fetch_queries_overpass_inside_cuenca():
    requested = []

    def fake(url):
        requested.append(url)
        return OVERPASS

    result = streets.StreetsSource(fake).fetch()
    query = parse_qs(urlparse(requested[0]).query)["data"][0]
    assert '"highway"' in query and "-2.98,-79.1,-2.82,-78.92" in query
    # The same query includes neighbourhoods, parishes and housing developments.
    assert '"place"' in query and '"boundary"="administrative"' in query
    assert result.summary == {"calles": 2, "tramos": 3, "barrios": 0, "salud": 0, "farmacias": 0}
    assert list(result.files) == [
        "calles/calles.geojson",
        "ciudad/barrios.json",
        "ciudad/salud.json",
        "ciudad/farmacias.json",
    ]
    assert '"amenity"="pharmacy"' in query


def test_parse_neighborhoods_takes_places_parishes_and_developments():
    elements = [
        {
            "type": "node",
            "lat": -2.9,
            "lon": -79.0,
            "tags": {"place": "neighbourhood", "name": "El Vergel"},
        },
        # A parish (area): its centre is kept, and it beats a neighbourhood of the same name.
        {
            "type": "node",
            "lat": -2.89,
            "lon": -78.98,
            "tags": {"place": "hamlet", "name": "Totoracocha"},
        },
        {
            "type": "relation",
            "center": {"lat": -2.8913562, "lon": -78.9826757},
            "tags": {"boundary": "administrative", "admin_level": "9", "name": "Totoracocha"},
        },
        {
            "type": "way",
            "center": {"lat": -2.89, "lon": -78.96},
            "tags": {"landuse": "residential", "name": "Cdla. de los Ingenieros"},
        },
        # A rural parish whose centre falls outside the city, a street and an unnamed place.
        {
            "type": "relation",
            "center": {"lat": -2.98, "lon": -79.2},
            "tags": {"boundary": "administrative", "name": "Baños"},
        },
        {
            "type": "way",
            "geometry": [{"lat": -2.9, "lon": -79.0}, {"lat": -2.9, "lon": -79.01}],
            "tags": {"highway": "residential", "name": "Calle Larga"},
        },
        {"type": "node", "lat": -2.9, "lon": -79.0, "tags": {"place": "hamlet"}},
    ]
    data = streets.parse_neighborhoods(json.dumps({"elements": elements}).encode())
    assert [(b["nombre"], b["tipo"]) for b in data["barrios"]] == [
        ("Cdla. de los Ingenieros", "urbanizacion"),
        ("El Vergel", "neighbourhood"),
        ("Totoracocha", "parroquia"),
    ]
    totoracocha = data["barrios"][2]
    assert (totoracocha["lat"], totoracocha["lon"]) == (-2.89136, -78.98268)


def test_parse_health_does_not_repeat_a_hospital_with_two_names():
    def hospital(name, lat):
        tags = {"amenity": "hospital", "name": name}
        return {"type": "node", "lat": lat, "lon": -79.0, "tags": tags}

    elements = [
        hospital("Hospital del Rio", -2.90020),
        hospital("Hospital Universitario del Río", -2.9),
        hospital("Hospital Militar", -2.9),  # next door, but another one
        hospital("HOSPITAL DE RICAURTE", -2.85),
    ]
    data = streets.parse_health(json.dumps({"elements": elements}).encode())
    assert [place["nombre"] for place in data["lugares"]] == [
        "Hospital Militar",
        "Hospital Universitario del Río",
        "Hospital de Ricaurte",
    ]


def test_parse_neighborhoods_leaves_out_names_that_name_nothing():
    elements = [
        {"type": "way", "center": {"lat": -2.9, "lon": -79.0}, "tags": tags}
        for tags in (
            {"landuse": "residential", "name": "condominio"},
            {"landuse": "residential", "name": "Terrreno"},
            {"landuse": "residential", "name": "Condominio Tarqui"},
        )
    ]
    data = streets.parse_neighborhoods(json.dumps({"elements": elements}).encode())
    assert [b["nombre"] for b in data["barrios"]] == ["Condominio Tarqui"]


def test_parse_health_classifies_and_drops_what_is_not_general_care():
    def place(name, amenity="hospital", kind="node", **extra):
        point = {"lat": -2.9, "lon": -79.0}
        base = point if kind == "node" else {"center": point}
        return {"type": kind, **base, "tags": {"amenity": amenity, "name": name, **extra}}

    elements = [
        place("Hospital Regional Vicente Corral Moscoso", kind="way", emergency="yes"),
        place("Subcentro de Salud Ricaurte", phone="+593 7 4209089"),
        place("Centro de Salud Carlos Elizalde", amenity="clinic", kind="way"),
        place("Clínica Cuenca"),
        place("Hospital Militar", emergency="yes"),  # emergencies, but not for everyone
        place("Clínica dental Dr. Monsalve"),  # dentist: out
        place("Centro de Rehabilitación y Fisioterapia"),  # rehabilitation: out
        place("Dispensario SSC Barabon"),  # neither hospital nor health centre by name
    ]
    data = streets.parse_health(json.dumps({"elements": elements}).encode())
    kinds = {place["nombre"]: place["tipo"] for place in data["lugares"]}
    assert kinds == {
        "Hospital Regional Vicente Corral Moscoso": "emergencias",
        "Subcentro de Salud Ricaurte": "centro_salud",
        "Centro de Salud Carlos Elizalde": "centro_salud",
        "Clínica Cuenca": "hospital",
        "Hospital Militar": "hospital",
    }
    ricaurte = next(place for place in data["lugares"] if "Ricaurte" in place["nombre"])
    assert ricaurte["telefono"] == "+593 7 4209089"


def test_parse_pharmacies_takes_all_without_repeating_any():
    def pharmacy(name, lat=-2.9, lon=-79.0, kind="node", **extra):
        point = {"lat": lat, "lon": lon}
        base = point if kind == "node" else {"center": point}
        tags = {"amenity": "pharmacy", **({"name": name} if name else {}), **extra}
        return {"type": kind, **base, "tags": tags}

    elements = [
        pharmacy("Farmacias Cruz Azul", opening_hours="24/7", phone="+593 7 2800000;072811111"),
        # The same shop, as a building: not repeated.
        pharmacy("Farmacias Cruz Azul", lat=-2.90002, kind="way"),
        # The same chain on another street: another pharmacy.
        pharmacy("Farmacias Cruz Azul", lat=-2.91),
        pharmacy(None, lon=-79.01, **{"addr:street": "Calle Larga", "addr:housenumber": "7-45"}),
        # Unnamed, next to a named one: the same one.
        pharmacy(None, lat=-2.91015),
        # The same name written differently, 11 m away.
        pharmacy("farmacias cruz azul", lat=-2.9101),
        {
            "type": "node",
            "lat": -2.9,
            "lon": -79.0,
            "tags": {"healthcare": "pharmacy", "name": "Botica"},
        },
        pharmacy("Lejos", lat=-3.5),  # outside the city
        {
            "type": "node",
            "lat": -2.9,
            "lon": -79.0,
            "tags": {"shop": "chemist", "name": "Droguería"},
        },
    ]
    data = streets.parse_pharmacies(json.dumps({"elements": elements}).encode())
    assert [(f["nombre"], f["lat"]) for f in data["farmacias"]] == [
        ("Botica", -2.9),
        ("Farmacias Cruz Azul", -2.91),
        ("Farmacias Cruz Azul", -2.9),
        (None, -2.9),
    ]
    assert data["farmacias"][3]["lon"] == -79.01
    cruz_azul = data["farmacias"][2]
    assert (cruz_azul["horario"], cruz_azul["telefono"]) == ("24/7", "+593 7 2800000")
    assert data["farmacias"][3]["direccion"] == "Calle Larga 7-45"
