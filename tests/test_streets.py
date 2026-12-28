import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from morlaco.sources import parish_centers, parishes, streets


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


def test_a_street_named_with_a_note_is_left_out():
    notes = [
        "Calle PRIVADA",
        "Entrada privada",
        'Calle sin nombre, es una entrada "privada"',
        'Es una calle "privada no tiene nombre de momento"',
        "Ingreso a propiedad privada",
    ]
    line = [{"lat": -2.9, "lon": -79.0}, {"lat": -2.901, "lon": -79.001}]
    roads = [{"tags": {"highway": "residential", "name": n}, "geometry": line} for n in notes]
    roads.append({"tags": {"highway": "residential", "name": "Primera"}, "geometry": line})
    content = json.dumps({"elements": roads}).encode()
    assert [f["properties"]["nombre"] for f in streets.parse_overpass(content)["features"]] == [
        "Primera"
    ]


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
    assert len(result.summary.pop("parroquias_sin_centro")) == 36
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
        # A parish: its centre is kept, and it beats a neighbourhood of the same name.
        {
            "type": "node",
            "lat": -2.89,
            "lon": -78.98,
            "tags": {"place": "hamlet", "name": "Totoracocha"},
        },
        {
            "type": "node",
            "id": 1349270696,
            "lat": -2.8913562,
            "lon": -78.9826757,
            "tags": {"amenity": "place_of_worship", "name": "Iglesia San Pablo"},
        },
        {
            "type": "way",
            "center": {"lat": -2.89, "lon": -78.96},
            "tags": {"landuse": "residential", "name": "Cdla. de los Ingenieros"},
        },
        # A settlement outside the city, a street and an unnamed place.
        {
            "type": "relation",
            "center": {"lat": -2.98, "lon": -79.2},
            "tags": {"boundary": "administrative", "name": "Angas"},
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


def center(element, lat=-2.9, lon=-79.0, **tags):
    kind, id_ = element
    point = {"lat": lat, "lon": lon}
    return {"type": kind, "id": id_, **point, "center": point, "tags": tags}


def neighborhoods_of(*elements):
    data = streets.parse_neighborhoods(json.dumps({"elements": elements}).encode())
    return {b["nombre"]: (b["tipo"], b["lat"], b["lon"]) for b in data["barrios"]}


def test_parishes_are_the_36_of_the_canton_at_their_town_center():
    assert sorted(parish_centers.CENTERS.values()) == sorted(
        p.name for p in parishes.PARISHES.values()
    )
    found = neighborhoods_of(
        # The village of a parish outside the city, and one written without its accent.
        center(("node", 249596733), -2.76617, -79.39686, place="village", name="Molleturo"),
        center(("node", 774502743), place="village", name="Sayausi"),
        # The outline of a parish, with its geometric centre.
        {
            "type": "relation",
            "id": 3693327,
            "center": {"lat": -2.85, "lon": -79.08},
            "tags": {"boundary": "administrative", "admin_level": "8", "name": "Sayausí"},
        },
    )
    assert found == {
        "Molleturo": ("parroquia", -2.76617, -79.39686),
        "Sayausí": ("parroquia", -2.9, -79.0),
    }
    # The query asks for the centres by their id.
    assert "249596733" in streets.QUERY


def test_a_community_is_not_a_parish():
    tags = {"boundary": "administrative", "admin_level": "9", "name": "Auquilula"}
    relation = {"type": "relation", "id": 1, "center": {"lat": -2.93, "lon": -78.93}, "tags": tags}
    assert neighborhoods_of(relation) == {"Auquilula": ("hamlet", -2.93, -78.93)}


def test_a_parish_without_its_center_is_reported():
    elements = [center(e) for e, name in parish_centers.CENTERS.items() if name != "Chaucha"]
    roads = json.loads(OVERPASS)["elements"]
    content = json.dumps({"elements": roads + elements}).encode()
    result = streets.StreetsSource(lambda _url: content).fetch()
    assert result.summary["parroquias_sin_centro"] == ["Chaucha"]


@pytest.mark.data
def test_the_published_parishes_are_inside_their_outline():
    city = Path(__file__).parent.parent / "datos" / "ciudad"
    places = json.loads((city / "barrios.json").read_text(encoding="utf-8"))["barrios"]
    outlines = json.loads((city / "parroquias.geojson").read_text(encoding="utf-8"))["features"]
    points = {p["nombre"]: (p["lon"], p["lat"]) for p in places if p["tipo"] == "parroquia"}
    assert set(points) == {f["properties"]["nombre"] for f in outlines}
    for outline in outlines:
        name = outline["properties"]["nombre"]
        (ring,) = outline["geometry"]["coordinates"]
        assert _inside(points[name], ring), name


def _inside(point, ring):
    lon, lat = point
    inside = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:], strict=False):
        if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def test_a_hospital_phone_that_cannot_be_dialled_is_dropped():
    phones = ["+593 7 2847427", "(07) 2844-111", "0991234567", "+593 7 875739", "0728161500"]
    elements = [
        {
            "type": "node",
            "id": i,
            "lat": -2.9,
            "lon": -79.0 + i / 100,
            "tags": {"amenity": "hospital", "name": f"Hospital {i}", "phone": phone},
        }
        for i, phone in enumerate(phones)
    ]
    data = streets.parse_health(json.dumps({"elements": elements}).encode())
    assert [p["telefono"] for p in data["lugares"]] == [*phones[:3], None, None]
