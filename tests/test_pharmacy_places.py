import json

from morlaco.output import DataStore
from morlaco.pharmacy_places import PharmacyPlaces


def _street(name, *points):
    geometry = {"type": "LineString", "coordinates": points}
    return {"properties": {"nombre": name}, "geometry": geometry}


STREETS = [
    _street("Turuhuayco", (-79.0, -2.89), (-78.99, -2.89)),
    _street("Enrique Espín", (-78.995, -2.895), (-78.995, -2.885)),
    _street("Avenida 24 de Mayo", (-79.0, -2.91), (-78.99, -2.91)),
    _street("Avenida Primero de Mayo", (-79.04, -2.905), (-79.03, -2.905)),
    _street("Avenida de las Américas", (-79.035, -2.91), (-79.035, -2.9)),
    _street("Avenida 10 de Agosto", (-79.01, -2.915), (-79.0, -2.915)),
    _street("Antonio Ramirez", (-79.005, -2.92), (-79.005, -2.91)),
    _street("Presidente Borrero", (-79.008, -2.92), (-79.008, -2.91)),
    _street("Aurelio Aguilar V.", (-79.002, -2.92), (-79.002, -2.91)),
    _street("Jhoan Moliere", (-79.009, -2.92), (-79.009, -2.91)),
    _street("Calle A", (-79.001, -2.92), (-79.001, -2.91)),
    _street("Camino a Racar", (-79.06, -2.87), (-79.05, -2.87)),
]


def _placed(tmp_path, *pharmacies, shops=()):
    store = DataStore(tmp_path)
    store.write("calles/calles.geojson", {"features": STREETS})
    store.write("ciudad/farmacias.json", {"farmacias": list(shops)})
    rows = [{"nombre": name, "direccion": address} for name, address in pharmacies]
    data = {"turnos": [{"inicio": "2026-12-05", "farmacias": rows}]}
    result = PharmacyPlaces(store).guard(json.loads(json.dumps(data)))
    return [(p.get("lat"), p.get("lon")) for p in result["turnos"][0]["farmacias"]]


def test_a_pharmacy_is_placed_at_its_corner_even_with_a_typo(tmp_path):
    assert _placed(tmp_path, ("Popular", "Turuhaico 6-50 y Enrique Espín")) == [(-2.89, -78.995)]


def test_another_street_with_half_the_name_is_not_taken_for_it(tmp_path):
    address = "Av. 24 de Mayo y Av. de las Américas"
    assert _placed(tmp_path, ("Hospirio", address)) == [(None, None)]


def test_a_street_written_another_way_is_the_same(tmp_path):
    for name, lon in (
        ("Antonio Ramírez y Av. Diez de Agosto", -79.005),
        ("Pte. Antonio Borrero y 10 de Agosto", -79.008),
        ("Aurelio Aguilar Vásquez y 10 de Agosto", -79.002),
        ("Johan Moliere y 10 de Agosto", -79.009),
        ("Antonio Ramírez 3 Av. Diez de Agosto", -79.005),
    ):
        assert _placed(tmp_path, ("Popular", name)) == [(-2.915, lon)], name
    # One initial is not enough to take one street for another.
    assert _placed(tmp_path, ("Popular", "Andrade y 10 de Agosto")) == [(None, None)]


def test_one_without_a_corner_is_placed_only_if_there_is_no_doubt(tmp_path):
    shop = {"nombre": "Popular Unidas", "lat": -2.8701, "lon": -79.055}
    wanted = ("Farmacia Popular Unidas", "Camino a Racar")
    assert _placed(tmp_path, wanted, shops=[shop]) == [(-2.8701, -79.055)]
    other = {**shop, "lon": -79.052}
    assert _placed(tmp_path, wanted, shops=[shop, other]) == [(None, None)]


def test_a_branch_takes_the_place_of_the_only_shop_of_its_brand_on_its_street(tmp_path):
    shop = {"nombre": "Medicity", "lat": -2.8701, "lon": -79.055}
    wanted = ("Farmacias Medicity Cuenca Racar", "Camino a Racar")
    assert _placed(tmp_path, wanted, shops=[shop]) == [(-2.8701, -79.055)]
    # A name that only shares a word with the branch is another shop.
    other = {"nombre": "Medicity Express", "lat": -2.8701, "lon": -79.055}
    assert _placed(tmp_path, wanted, shops=[other]) == [(None, None)]
    assert _placed(tmp_path, wanted, shops=[shop, {**shop, "lon": -79.052}]) == [(None, None)]
