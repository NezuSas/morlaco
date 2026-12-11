import csv
import io
import zipfile

import pytest

from morlaco import gtfs


def table(text):
    return list(csv.DictReader(io.StringIO(text)))


def shape(line, direction, toward, coords, kind="linea"):
    return {
        "type": "Feature",
        "properties": {"linea": line, "tipo": kind, "hacia": toward, "sentido": direction},
        "geometry": {"type": "LineString", "coordinates": coords},
    }


SCHEDULE = {
    "lunes_viernes": {"inicio": "05:50", "fin": "21:15", "intervalo_min": 9},
    "sabados": {"inicio": "06:00", "fin": "20:30", "intervalo_min": 12},
    "domingos": None,
}
ROUTES = [
    {
        "linea": "7",
        "compania": "UNCOMETRO",
        "sentido": "ida",
        "origen": "TRIGALES",
        "destino": "MALL DEL RIO",
        "horarios": SCHEDULE,
    },
    {
        "linea": "7",
        "compania": "UNCOMETRO",
        "sentido": "retorno",
        "origen": "MALL DEL RIO",
        "destino": "",
        "horarios": SCHEDULE,
    },
]
# Outbound to the east (about 2.2 km) and inbound along the parallel street.
OUTBOUND = [[-79.02, -2.9], [-79.01, -2.9], [-79.0, -2.9]]
INBOUND = [[-79.0, -2.9001], [-79.01, -2.9001], [-79.02, -2.9001]]
LINES = [
    shape("7", "ida", "Mall del Rio", OUTBOUND),
    shape("7", "retorno", "Trigales Altos", INBOUND),
    shape("7", "ida", "Capulies", [[-79.0, -2.9], [-78.99, -2.89]], kind="alargue"),
]
STOPS = [
    {
        "properties": {"id": 10, "ubicacion": "AV. X INTERSECCION CALLE ZETA"},
        "geometry": {"coordinates": [-79.012, -2.90005]},
    },
    {
        "properties": {"id": 11, "ubicacion": "PARADA LEJANA"},
        "geometry": {"coordinates": [-79.012, -2.91]},
    },
    {
        "properties": {"id": 12, "ubicacion": "AV. Z"},
        "geometry": {"coordinates": [-79.005, -2.90002]},
    },
]


def test_gtfs_time_allows_more_than_24_hours():
    assert gtfs.gtfs_time(5 * 3600 + 50 * 60) == "05:50:00"
    assert gtfs.gtfs_time(25 * 3600 + 61) == "25:01:01"


def test_project_onto_the_line():
    accumulated = gtfs.cumulative_path(OUTBOUND)
    assert accumulated[-1] == pytest.approx(2224, abs=5)
    meters, distance = gtfs.project([-79.01, -2.9001], OUTBOUND, accumulated)
    assert meters == pytest.approx(1112, abs=5)
    assert distance == pytest.approx(11, abs=1)


def test_choose_shapes_splits_two_inbound_shapes_by_destination():
    lines = [
        shape("11B", "retorno", "San Pedro", OUTBOUND),
        shape("11B", "retorno", "Centenario", INBOUND),
    ]
    routes = [{"linea": "11B", "sentido": "ida", "destino": "CENTENARIO"}]
    chosen = gtfs.choose_shapes(lines, routes)
    assert chosen[("11B", "ida")]["properties"]["hacia"] == "Centenario"
    assert chosen[("11B", "retorno")]["properties"]["hacia"] == "San Pedro"


def test_choose_shapes_swaps_directions_when_the_csv_names_them_backwards():
    # In the shapefile the 13B's "ida" goes to Mall del Río; in the CSV, "ida" goes to the IESS.
    lines = [
        shape("13B", "ida", "Mall del Río", OUTBOUND),
        shape("13B", "retorno", "IESS", INBOUND),
    ]
    routes = [
        {"linea": "13B", "sentido": "ida", "origen": "MALL DEL RIO", "destino": "IESS"},
        {"linea": "13B", "sentido": "retorno", "origen": "IESS", "destino": "MALL DEL RIO"},
    ]
    chosen = gtfs.choose_shapes(lines, routes)
    assert chosen[("13B", "ida")]["properties"]["hacia"] == "IESS"
    assert chosen[("13B", "retorno")]["properties"]["hacia"] == "Mall del Río"
    # If they already match, or the CSV gives no clues, they stay as they are.
    good_routes = [{**r, "sentido": "retorno" if r["sentido"] == "ida" else "ida"} for r in routes]
    assert (
        gtfs.choose_shapes(lines, good_routes)[("13B", "ida")]["properties"]["hacia"]
        == "Mall del Río"
    )
    without_names = [
        {"linea": "13B", "sentido": s, "origen": "", "destino": ""} for s in ("ida", "retorno")
    ]
    assert (
        gtfs.choose_shapes(lines, without_names)[("13B", "ida")]["properties"]["hacia"]
        == "Mall del Río"
    )


def test_endpoints_fill_in_what_is_missing_from_the_shape():
    route_shapes = gtfs.choose_shapes(LINES, ROUTES)
    assert gtfs.endpoints("7", "retorno", ROUTES[1], route_shapes) == (
        "MALL DEL RIO",
        "Trigales Altos",
    )


def test_company_name():
    assert gtfs.company_name("TURISMO BANIOS") == "Turismo Baños"
    assert gtfs.company_name("SIT") == "SIT"
    assert gtfs.company_name("UNCOMETRO") == "Uncometro"


def test_build_makes_a_frequency_based_feed():
    files, summary = gtfs.build(ROUTES, LINES, STOPS)
    assert set(files) == {
        "agency.txt", "routes.txt", "trips.txt", "stops.txt", "stop_times.txt",
        "frequencies.txt", "shapes.txt", "calendar.txt", "feed_info.txt",
    }  # fmt: skip
    (route,) = table(files["routes.txt"])
    assert (route["route_id"], route["route_short_name"], route["route_type"]) == ("L7", "7", "3")
    assert route["route_long_name"] == "Trigales - Mall del Río"

    trips = table(files["trips.txt"])
    # Both directions, Monday to Friday and Saturdays (no service on Sundays).
    assert sorted(v["trip_id"] for v in trips) == [
        "L7-ida-LV",
        "L7-ida-SA",
        "L7-retorno-LV",
        "L7-retorno-SA",
    ]
    assert {v["trip_headsign"] for v in trips} == {"Mall del Río", "Trigales Altos"}

    frequency = next(f for f in table(files["frequencies.txt"]) if f["trip_id"] == "L7-ida-LV")
    assert frequency == {
        "trip_id": "L7-ida-LV", "start_time": "05:50:00", "end_time": "21:15:00",
        "headway_secs": "540", "exact_times": "0",
    }  # fmt: skip
    assert [c["service_id"] for c in table(files["calendar.txt"])] == ["LV", "SA"]
    assert summary["rutas"] == 1 and summary["viajes"] == 4


def test_build_orders_the_stops_and_estimates_the_times():
    files, _ = gtfs.build(ROUTES, LINES, STOPS)
    schedules = [h for h in table(files["stop_times.txt"]) if h["trip_id"] == "L7-ida-LV"]
    assert [h["stop_id"] for h in schedules] == ["T-L7-trigales", "P10", "P12", "T-L7-mall-del-rio"]
    distances = [float(h["shape_dist_traveled"]) for h in schedules]
    assert distances == sorted(distances) and len(set(distances)) == len(distances)
    assert schedules[0]["arrival_time"] == "05:50:00"
    # 2.2 km at 15 km/h take about 9 minutes.
    assert schedules[-1]["arrival_time"].startswith("05:58") or schedules[-1][
        "arrival_time"
    ].startswith("05:59")


def test_build_shares_nearby_terminals_and_skips_unused_stops():
    files, _ = gtfs.build(ROUTES, LINES, STOPS)
    stops = {p["stop_id"]: p for p in table(files["stops.txt"])}
    # The outbound arrival and the inbound departure are 11 m apart: the same terminal.
    assert "T-L7-mall-del-rio" in stops and "T-L7-mall-del-rio-2" not in stops
    assert stops["T-L7-mall-del-rio"]["stop_name"] == "Terminal Mall del Río"
    assert stops["P10"]["stop_name"] == "Av. X y Calle Zeta"
    assert "P11" not in stops  # more than 25 m from the path


def test_far_terminals_with_the_same_name_are_different_stops():
    far = [
        shape("7", "ida", "Mall del Rio", OUTBOUND),
        shape("7", "retorno", "Trigales Altos", [[-78.98, -2.88], *INBOUND]),
    ]
    files, _ = gtfs.build(ROUTES, far, [])
    ids = {p["stop_id"] for p in table(files["stops.txt"])}
    assert {"T-L7-mall-del-rio", "T-L7-mall-del-rio-2"} <= ids


def test_to_zip_does_not_change_when_the_data_does_not():
    files, _ = gtfs.build(ROUTES, LINES, STOPS)
    first, second = gtfs.to_zip(files), gtfs.to_zip(dict(files))
    assert first == second
    with zipfile.ZipFile(io.BytesIO(first)) as z:
        assert sorted(z.namelist()) == sorted(files)
        assert z.read("routes.txt").decode() == files["routes.txt"]
        # Same on Windows as on Linux (the automatic update runs on Linux).
        assert {i.create_system for i in z.infolist()} == {3}


def test_stop_name_keeps_house_numbers_and_road_forks():
    assert gtfs.stop_name("12 DE ABRIL INTERSECCION 1-17") == "12 de Abril 1-17"
    assert gtfs.stop_name("Camino a Ricaurte y la Y") == "Camino a Ricaurte y la Y"
    assert gtfs.stop_name("CALLE LA Y DE LA DOLOROSA") == "Calle la Y de la Dolorosa"


def test_stop_name_drops_calle_before_avenida():
    assert gtfs.stop_name("CALLE AV. REMIGIO CRESPO INTERSECCION AGUSTIN CUEVA") == (
        "Av. Remigio Crespo y Agustín Cueva"
    )
    assert gtfs.stop_name("CALLE SANGURIMA INTERSECCION LUIS CORDERO") == (
        "Calle Sangurima y Luis Cordero"
    )


def test_two_stops_half_a_block_apart_become_one():
    # P10 is at -79.012; this one, about 33 m further along the same path.
    other_corner = {
        "properties": {"id": 13, "ubicacion": "AV X Y CALLE ZETA, AL FRENTE"},
        "geometry": {"coordinates": [-79.0117, -2.90004]},
    }
    files, _ = gtfs.build(ROUTES, LINES, [*STOPS, other_corner])
    schedules = [h for h in table(files["stop_times.txt"]) if h["trip_id"] == "L7-ida-LV"]
    assert [h["stop_id"] for h in schedules] == ["T-L7-trigales", "P10", "P12", "T-L7-mall-del-rio"]
    # Each trip keeps one of the two (the one it reaches first).
    for trip in {h["trip_id"] for h in table(files["stop_times.txt"])}:
        stops = [h["stop_id"] for h in table(files["stop_times.txt"]) if h["trip_id"] == trip]
        assert not {"P10", "P13"} <= set(stops)
