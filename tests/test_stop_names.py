from morlaco.output import DataStore
from morlaco.stop_names import StopNames


def _feature(name, coordinates, kind="LineString"):
    geometry = {"type": kind, "coordinates": coordinates}
    return {"properties": {"nombre": name}, "geometry": geometry}


def _stops(tmp_path, *stops):
    store = DataStore(tmp_path)
    line = _feature("L1", [(-79.0, -2.9), (-78.95, -2.9)])
    store.write("buses/lineas.geojson", {"features": [line]})
    cross = _feature("Los Andes", [(-78.99, -2.9003), (-78.99, -2.899)])
    store.write("calles/calles.geojson", {"features": [cross]})
    place = {"nombre": "Monay", "lat": -2.9, "lon": -78.961}
    store.write("ciudad/barrios.json", {"barrios": [place]})
    data = {"features": [_feature(name, point, "Point") for name, point in stops]}
    return [f["properties"] for f in StopNames(store).guard(data)["features"]]


def test_stops_with_the_same_name_say_what_is_next_to_them(tmp_path):
    points = [(-78.99, -2.9), (-78.96, -2.9), (-78.975, -2.9)]
    names = [s["nombre"] for s in _stops(tmp_path, *(("Autopista", p) for p in points))]
    assert names == ["Autopista (junto a Los Andes)", "Autopista (cerca de Monay)", "Autopista"]


def test_the_two_sides_of_a_street_keep_their_name(tmp_path):
    stop = ("Autopista", (-78.99, -2.9))
    assert [s["nombre"] for s in _stops(tmp_path, stop, stop)] == ["Autopista"] * 2


def test_a_stop_far_from_every_line_is_marked(tmp_path):
    near, far = _stops(tmp_path, ("A", (-78.99, -2.9001)), ("B", (-78.99, -2.91)))
    assert "sin_linea_cerca" not in near and far["sin_linea_cerca"] is True


def test_repeated_stops_take_what_tells_them_apart(tmp_path):
    store = DataStore(tmp_path)
    store.write("buses/lineas.geojson", {"features": []})
    along = _feature("1 de Septiembre", [(-79.0, -2.9002), (-78.95, -2.9002)])
    store.write("calles/calles.geojson", {"features": [along]})
    places = [
        {"nombre": "Misicata", "lat": -2.9, "lon": -78.99},
        {"nombre": "Huishil", "lat": -2.9, "lon": -78.97},
    ]
    store.write("ciudad/barrios.json", {"barrios": places})
    points = [(-78.99, -2.9), (-78.97, -2.9), (-78.955, -2.9)]
    data = {"features": [_feature("Vía a Huizhil", p, "Point") for p in points]}
    names = [f["properties"]["nombre"] for f in StopNames(store).guard(data)["features"]]
    # The street they all have next to them says nothing; a name written another way is not news.
    assert names == [
        "Vía a Huizhil (cerca de Misicata)",
        "Vía a Huizhil (junto a 1 de Septiembre)",
        "Vía a Huizhil (junto a 1 de Septiembre)",
    ]
