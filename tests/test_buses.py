import json
import urllib.error

import pytest
from test_route_shapes import _shapefile_zip

from morlaco.sources import buses, route_shapes

ROUTES = (
    '"LINEA","COMPANIA","SENTIDO","ORIGEN","DESTINO","LUNES_VIERNES_INICIO",'
    '"LUNES_VIERNES_FIN","LUNES_VIERNES_INTERVALO","SABADOS_INICIO","SABADOS_FIN",'
    '"SABADOS_INTERVALO","DOMINGOS_INICIO","DOMINGOS_FIN","DOMINGOS_INTERVALO"\n'
    '"10","URBA","IDA","A","B","6:00","20:00","0:20","","","","","",""\n'
    '"1","SIT","RETORNO","KENNEDY","LIRIO","6:00","21:30","0:09","6:00","21:15","0:12",'
    '"6:00","20:15","0:15"\n'
    '"1","SIT","IDA","LIRIO","KENNEDY","5:50","21:15","0:09","5:50","20:30","0:12",'
    '"6:00","20:00","0:15"\n'
)

PATHS = (
    "LINEA,PUNTO_RECORRIDO,SENTIDO\n"
    "2,PARQUE,IDA\n"
    "1,TERMINAL LIRIO,IDA\n"
    "1,SECTOR GULAG,IDA\n"
    "1,KENNEDY,RETORNO\n"
    "11B,FERIA LIBRE,IDA\n"
)

STOPS = (
    "N,Ubicacion,Latitud,Longitud,Paleta\n"
    "1,AV 3 DE NOVIEMBRE INTERSECCION RAMON BORRERO,-2.895.956,-79.014.574,SI\n"
    "2,AV 10 DE AGOSTO,-2.9,-79.01,NO\n"
    "3,COORDENADA ROTA,,,SI\n"
    "4,FUERA DE CUENCA,-0.180.653,-78.467.838,SI\n"
)


def test_interval_minutes():
    assert buses.interval_minutes("0:09") == 9
    assert buses.interval_minutes("1:05") == 65
    assert buses.interval_minutes("15") == 15
    assert buses.interval_minutes("") is None
    assert buses.interval_minutes("n/d") is None


def test_parse_routes_sorts_by_line_number_and_direction():
    routes = buses.parse_routes(ROUTES)
    assert [(r["linea"], r["sentido"]) for r in routes] == [
        ("1", "ida"),
        ("1", "retorno"),
        ("10", "ida"),
    ]
    assert routes[0]["horarios"]["lunes_viernes"] == {
        "inicio": "05:50",
        "fin": "21:15",
        "intervalo_min": 9,
    }


def test_parse_routes_without_weekend_service():
    line10 = buses.parse_routes(ROUTES)[2]
    assert line10["horarios"]["sabados"] is None
    assert line10["horarios"]["domingos"] is None


def test_parse_paths_groups_and_keeps_the_order():
    assert buses.parse_paths(PATHS) == [
        {
            "linea": "1",
            "sentidos": {"ida": ["TERMINAL LIRIO", "SECTOR GULAG"], "retorno": ["KENNEDY"]},
            "pasa_por": {"ida": ["Terminal Lirio", "Sector Gulag"], "retorno": ["Kennedy"]},
        },
        {"linea": "2", "sentidos": {"ida": ["PARQUE"]}, "pasa_por": {"ida": ["Parque"]}},
        {
            "linea": "11B",
            "sentidos": {"ida": ["FERIA LIBRE"]},
            "pasa_por": {"ida": ["Feria Libre"]},
        },
    ]


def test_parse_stops_discards_broken_and_outside_cuenca():
    stops, discarded = buses.parse_stops(STOPS)
    assert discarded == 2
    first, second = stops["features"]
    assert first["geometry"]["coordinates"] == pytest.approx([-79.014574, -2.895956])
    assert first["properties"] == {
        "id": 1,
        "ubicacion": "AV 3 DE NOVIEMBRE INTERSECCION RAMON BORRERO",
        "nombre": "Av. 3 de Noviembre y Ramón Borrero",
        "tiene_paleta": True,
        "fuente": "portal",
    }
    assert second["properties"]["tiene_paleta"] is False


# The IDE: a stop some 15 m from the portal's 2 (the same one), a new one and one without point.
IDE_STOPS = json.dumps({"features": [
    {"geometry": {"type": "MultiPoint", "coordinates": [[-79.0101, -2.9001]]},
     "properties": {"gid": 7, "descripcio": "Av. 10 de Agosto y Fray Vicente Solano"}},
    {"geometry": {"type": "MultiPoint", "coordinates": [[-79.02, -2.91]]},
     "properties": {"gid": 8, "descripcio": "CALLE LARGA INTERSECCION HUAYNA CAPAC"}},
    {"geometry": None, "properties": {"gid": 9, "descripcio": "Sin punto"}},
]}).encode()  # fmt: skip


def _ide_feature(line, name, direction):
    return {
        "type": "Feature",
        "properties": {"linename": line, "name": f"L{line} {name}", "direction": direction,
                       "length": "16.9km", "empresa": "SIT"},
        "geometry": {"type": "MultiLineString",
                     "coordinates": [[[-79.04, -2.9275], [-79.01, -2.92], [-78.99, -2.89]]]},
    }  # fmt: skip


def _downloader(ide=None, published_lines=None, ide_stops=IDE_STOPS, published_stops=None):
    """A fake portal. `ide` replaces the IDE's response (an exception, to make it fail)."""
    contents = {"rutas": ROUTES, "recorridos": PATHS, "paradas": STOPS}
    shapefile_zip = _shapefile_zip(
        [
            (
                [(721000.0, 9679000.0), (721000.0, 9680000.0)],
                {
                    "linename": "1",
                    "name": "L1 Kennedy",
                    "direction": ">",
                    "length": "20.9km",
                    "empresa": "SIT",
                },
            )
        ]
    )

    ide_layers = {
        route_shapes.ide_url(line): json.dumps({"features": [
            _ide_feature(line, "Norte", ">"), _ide_feature(line, "Sur", "<"),
        ]}).encode()
        for line in route_shapes.IDE_LINES
    }  # fmt: skip

    def fake(url):
        if url == "zip/rutas":
            return shapefile_zip
        if url == route_shapes.STREETS:
            return b'{"features": []}'  # no streets: the extensions stay as they come
        if url in ide_layers:
            if isinstance(ide, Exception):
                raise ide
            return ide_layers[url]
        if url == buses.IDE_STOPS:
            if isinstance(ide_stops, Exception):
                raise ide_stops
            return ide_stops
        if url == buses.PUBLISHED_STOPS and published_stops is not None:
            return published_stops
        if url == route_shapes.PUBLISHED_LINES and published_lines is not None:
            if isinstance(published_lines, Exception):
                raise published_lines
            return published_lines
        for key, identifier in buses.DATASETS.items():
            if url.endswith(f"package_show?id={identifier}"):
                package = {
                    "id": identifier,
                    "name": key,
                    "title": key.title(),
                    "license_title": "Creative Commons Non-Commercial (Cualquiera)",
                    "resources": [
                        {"format": "CSV", "created": "2026", "url": f"csv/{key}"},
                        {"format": "ZIP", "name": "RutasTransporteGeo.zip", "url": f"zip/{key}"},
                    ],
                }
                return json.dumps({"success": True, "result": package}).encode()
            if url == f"csv/{key}":
                # The real path comes in Windows-1252.
                return contents[key].encode("cp1252")
        raise AssertionError(f"unexpected URL: {url}")

    return fake


def test_fetch_queries_the_ckan_api():
    fake = _downloader()
    result = buses.BusesSource(fake).fetch()
    assert result.summary == {
        "trazados": 1 + 2 * len(route_shapes.IDE_LINES),
        "rutas": 3,
        "lineas": 2,
        "lineas_con_recorrido": 3,
        "paradas": 3,
        "paradas_descartadas": 2,
        "paradas_ide": 1,
        "gtfs": result.summary["gtfs"],
    }
    assert result.summary["gtfs"]["rutas"] == 1
    assert result.files["gtfs/cuenca-buses.zip"][:2] == b"PK"
    stops = result.files["buses/paradas.geojson"]
    assert stops["metadata"]["licencia"].startswith("Creative Commons Non-Commercial")
    lines = result.files["buses/lineas.geojson"]
    assert lines["features"][0]["properties"]["linea"] == "1"
    assert "2022" in lines["metadata"]["nota"]
    for line in route_shapes.IDE_LINES:
        from_ide = [f["properties"] for f in lines["features"] if f["properties"]["linea"] == line]
        assert [(p["sentido"], p["fuente"]) for p in from_ide] == [
            ("ida", "ide"),
            ("retorno", "ide"),
        ]


def _published(*lines):
    return json.dumps({"features": [
        {"type": "Feature", "properties": {"linea": line, "tipo": "linea", "sentido": direction,
         "fuente": "ide", "hacia": direction}, "geometry": {"type": "LineString",
         "coordinates": [[-79.0, -2.9], [-78.99, -2.89]]}}
        for line in lines for direction in ("ida", "retorno")
    ]}).encode()  # fmt: skip


def test_uses_the_published_shapes_if_the_ide_does_not_respond(capsys):
    down = urllib.error.URLError("ide.cuenca.gob.ec: [Errno 110] Connection timed out")
    result = buses.BusesSource(_downloader(down, _published(*route_shapes.IDE_LINES))).fetch()
    lines = result.files["buses/lineas.geojson"]
    assert lines["metadata"]["ide_sin_respuesta"] == list(route_shapes.IDE_LINES)
    for line in route_shapes.IDE_LINES:
        from_ide = [f["properties"] for f in lines["features"] if f["properties"]["linea"] == line]
        assert [p["sentido"] for p in from_ide] == ["ida", "retorno"]
    assert "la IDE no responde" in capsys.readouterr().err


def test_fails_with_the_ide_error_if_there_are_no_published_shapes():
    down = urllib.error.URLError("ide.cuenca.gob.ec: timed out")
    with pytest.raises(urllib.error.URLError, match="ide.cuenca.gob.ec"):
        buses.BusesSource(_downloader(down, urllib.error.URLError("sin red"))).fetch()
    with pytest.raises(urllib.error.URLError, match="ide.cuenca.gob.ec"):
        buses.BusesSource(_downloader(down, _published("99"))).fetch()


def test_an_ide_data_error_is_not_covered_up_with_the_published_shapes():
    with pytest.raises(urllib.error.HTTPError):
        buses.BusesSource(_downloader(
            urllib.error.HTTPError("u", 400, "Bad Request", None, None), _published("4", "27")
        )).fetch()  # fmt: skip


def test_adds_the_ide_stops_missing_from_the_portal():
    stops = buses.BusesSource(_downloader()).fetch().files["buses/paradas.geojson"]
    from_ide = [f["properties"] for f in stops["features"] if f["properties"]["fuente"] == "ide"]
    assert from_ide == [{
        "id": buses.IDE_ID_OFFSET + 8, "ubicacion": "CALLE LARGA INTERSECCION HUAYNA CAPAC",
        "nombre": "Calle Larga y Huayna Cápac", "fuente": "ide",
    }]  # fmt: skip
    assert stops["metadata"]["ide"]["sumadas"] == 1
    assert stops["metadata"]["ide"]["repetidas"] == 1
    assert "ide_sin_respuesta" not in stops["metadata"]


def test_keeps_the_published_ide_stops_if_the_ide_does_not_respond(capsys):
    down = urllib.error.URLError("ide.cuenca.gob.ec: timed out")

    def stop(identifier, lon, lat, source):
        return {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [lon, lat]},
            "properties": {"id": identifier, "ubicacion": "X", "nombre": "X", "fuente": source},
        }

    ide_stop = stop(buses.IDE_ID_OFFSET + 50, -79.03, -2.92, "ide")
    portal_stop = stop(1, -79.0, -2.9, "portal")
    published_stops = json.dumps({"features": [ide_stop, portal_stop]}).encode()
    fake = _downloader(ide_stops=down, published_stops=published_stops)
    stops = buses.BusesSource(fake).fetch().files["buses/paradas.geojson"]
    ids = [f["properties"]["id"] for f in stops["features"]]
    assert ids[-1] == buses.IDE_ID_OFFSET + 50 and 1 not in ids[2:]
    assert stops["metadata"]["ide_sin_respuesta"] is True
    assert "la IDE no responde" in capsys.readouterr().err


def test_ide_stops_with_broken_data_fail():
    with pytest.raises(ValueError):
        buses.parse_ide_stops(b'{"error": "capa no encontrada"}')


def test_missing_shapes_say_which_source_is_missing():
    lines = buses.BusesSource(_downloader()).fetch().files["buses/lineas.geojson"]
    pending = lines["metadata"]["trazados_pendientes"]
    named = {line for p in pending for line in p["lineas"]}
    assert {"100", "18", "1", "5", "10", "13", "14", "23", "26"} <= named
    assert all(p["falta"] and p["que"] for p in pending)


def _named_stop(identifier, name, lon, **extra):
    properties = {"id": identifier, "nombre": name, **extra}
    geometry = {"type": "Point", "coordinates": [lon, -2.9]}
    return {"type": "Feature", "properties": properties, "geometry": geometry}


def test_a_stop_listed_several_times_in_one_place_is_merged():
    stops = [
        _named_stop(1, "San Joaquín", -79.0, tiene_paleta=False),
        _named_stop(2, "San Joaquín", -79.0, tiene_paleta=True),
        _named_stop(3, "San Joaquín", -79.0001, tiene_paleta=False),  # 11 m: the other side
        _named_stop(4, "Otra", -79.0, tiene_paleta=False),
    ]
    merged = buses.merge_repeated_stops(stops)
    assert [s["properties"]["id"] for s in merged] == [1, 3, 4]
    assert merged[0]["properties"]["tiene_paleta"] is True
    assert stops[0]["properties"]["tiene_paleta"] is False
