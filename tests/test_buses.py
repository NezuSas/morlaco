import json
import urllib.error

import pytest
from test_trazados import _zip_shapefile

from morlaco.fuentes import buses, trazados

RUTAS = (
    '"LINEA","COMPANIA","SENTIDO","ORIGEN","DESTINO","LUNES_VIERNES_INICIO",'
    '"LUNES_VIERNES_FIN","LUNES_VIERNES_INTERVALO","SABADOS_INICIO","SABADOS_FIN",'
    '"SABADOS_INTERVALO","DOMINGOS_INICIO","DOMINGOS_FIN","DOMINGOS_INTERVALO"\n'
    '"10","URBA","IDA","A","B","6:00","20:00","0:20","","","","","",""\n'
    '"1","SIT","RETORNO","KENNEDY","LIRIO","6:00","21:30","0:09","6:00","21:15","0:12",'
    '"6:00","20:15","0:15"\n'
    '"1","SIT","IDA","LIRIO","KENNEDY","5:50","21:15","0:09","5:50","20:30","0:12",'
    '"6:00","20:00","0:15"\n'
)

RECORRIDOS = (
    "LINEA,PUNTO_RECORRIDO,SENTIDO\n"
    "2,PARQUE,IDA\n"
    "1,TERMINAL LIRIO,IDA\n"
    "1,SECTOR GULAG,IDA\n"
    "1,KENNEDY,RETORNO\n"
    "11B,FERIA LIBRE,IDA\n"
)

PARADAS = (
    "N,Ubicacion,Latitud,Longitud,Paleta\n"
    "1,AV 3 DE NOVIEMBRE INTERSECCION RAMON BORRERO,-2.895.956,-79.014.574,SI\n"
    "2,AV 10 DE AGOSTO,-2.9,-79.01,NO\n"
    "3,COORDENADA ROTA,,,SI\n"
    "4,FUERA DE CUENCA,-0.180.653,-78.467.838,SI\n"
)


def test_intervalo_minutos():
    assert buses.intervalo_minutos("0:09") == 9
    assert buses.intervalo_minutos("1:05") == 65
    assert buses.intervalo_minutos("15") == 15
    assert buses.intervalo_minutos("") is None
    assert buses.intervalo_minutos("n/d") is None


def test_parsear_rutas_ordena_por_numero_de_linea_y_sentido():
    rutas = buses.parsear_rutas(RUTAS)
    assert [(r["linea"], r["sentido"]) for r in rutas] == [
        ("1", "ida"),
        ("1", "retorno"),
        ("10", "ida"),
    ]
    assert rutas[0]["horarios"]["lunes_viernes"] == {
        "inicio": "05:50",
        "fin": "21:15",
        "intervalo_min": 9,
    }


def test_parsear_rutas_sin_servicio_el_fin_de_semana():
    linea10 = buses.parsear_rutas(RUTAS)[2]
    assert linea10["horarios"]["sabados"] is None
    assert linea10["horarios"]["domingos"] is None


def test_parsear_recorridos_agrupa_y_conserva_el_orden():
    assert buses.parsear_recorridos(RECORRIDOS) == [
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


@pytest.mark.parametrize(
    ("texto", "enteros", "esperado"),
    [
        ("-2.895.956", 1, -2.895956),
        ("-79.014.574", 2, -79.014574),
        ("-2.895956", 1, -2.895956),  # una coordenada bien escrita no se altera
        ("-2.9", 1, -2.9),
    ],
)
def test_corregir_coordenada(texto, enteros, esperado):
    assert buses.corregir_coordenada(texto, enteros) == pytest.approx(esperado)


def test_corregir_coordenada_vacia_falla():
    with pytest.raises(ValueError):
        buses.corregir_coordenada("", 1)


def test_parsear_paradas_descarta_rotas_y_fuera_de_cuenca():
    paradas, descartadas = buses.parsear_paradas(PARADAS)
    assert descartadas == 2
    primera, segunda = paradas["features"]
    assert primera["geometry"]["coordinates"] == pytest.approx([-79.014574, -2.895956])
    assert primera["properties"] == {
        "id": 1,
        "ubicacion": "AV 3 DE NOVIEMBRE INTERSECCION RAMON BORRERO",
        "nombre": "Av. 3 de Noviembre y Ramón Borrero",
        "tiene_paleta": True,
        "fuente": "portal",
    }
    assert segunda["properties"]["tiene_paleta"] is False


def test_csv_mas_reciente():
    paquete = {
        "resources": [
            {"format": "CSV", "created": "2025-03-01T00:00:00", "url": "viejo"},
            {"format": "ODS", "created": "2026-05-01T00:00:00", "url": "hoja"},
            {"format": "csv", "created": "2026-04-01T00:00:00", "url": "nuevo"},
        ]
    }
    assert buses.csv_mas_reciente(paquete)["url"] == "nuevo"
    with pytest.raises(ValueError):
        buses.csv_mas_reciente({"name": "vacio", "resources": []})


# La IDE: una parada a unos 15 m de la 2 del portal (la misma), una nueva y una sin punto.
PARADAS_IDE = json.dumps({"features": [
    {"geometry": {"type": "MultiPoint", "coordinates": [[-79.0101, -2.9001]]},
     "properties": {"gid": 7, "descripcio": "Av. 10 de Agosto y Fray Vicente Solano"}},
    {"geometry": {"type": "MultiPoint", "coordinates": [[-79.02, -2.91]]},
     "properties": {"gid": 8, "descripcio": "CALLE LARGA INTERSECCION HUAYNA CAPAC"}},
    {"geometry": None, "properties": {"gid": 9, "descripcio": "Sin punto"}},
]}).encode()  # fmt: skip


def _entidad_ide(linea, nombre, direccion):
    return {
        "type": "Feature",
        "properties": {"linename": linea, "name": f"L{linea} {nombre}", "direction": direccion,
                       "length": "16.9km", "empresa": "SIT"},
        "geometry": {"type": "MultiLineString",
                     "coordinates": [[[-79.04, -2.9275], [-79.01, -2.92], [-78.99, -2.89]]]},
    }  # fmt: skip


def _descargador(ide=None, publicadas=None, paradas_ide=PARADAS_IDE, paradas_publicadas=None):
    """Un portal falso. `ide` reemplaza la respuesta de la IDE (una excepción para que falle)."""
    contenidos = {"rutas": RUTAS, "recorridos": RECORRIDOS, "paradas": PARADAS}
    shapefile_zip = _zip_shapefile(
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

    capas_ide = {
        trazados.url_ide(linea): json.dumps({"features": [
            _entidad_ide(linea, "Norte", ">"), _entidad_ide(linea, "Sur", "<"),
        ]}).encode()
        for linea in trazados.LINEAS_IDE
    }  # fmt: skip

    def falso(url):
        if url == "zip/rutas":
            return shapefile_zip
        if url == trazados.CALLES:
            return b'{"features": []}'  # sin calles: los alargues quedan como vienen
        if url in capas_ide:
            if isinstance(ide, Exception):
                raise ide
            return capas_ide[url]
        if url == buses.PARADAS_IDE:
            if isinstance(paradas_ide, Exception):
                raise paradas_ide
            return paradas_ide
        if url == buses.PARADAS_PUBLICADAS and paradas_publicadas is not None:
            return paradas_publicadas
        if url == trazados.LINEAS_PUBLICADAS and publicadas is not None:
            if isinstance(publicadas, Exception):
                raise publicadas
            return publicadas
        for clave, identificador in buses.DATASETS.items():
            if url.endswith(f"package_show?id={identificador}"):
                paquete = {
                    "id": identificador,
                    "name": clave,
                    "title": clave.title(),
                    "license_title": "Creative Commons Non-Commercial (Cualquiera)",
                    "resources": [
                        {"format": "CSV", "created": "2026", "url": f"csv/{clave}"},
                        {"format": "ZIP", "name": "RutasTransporteGeo.zip", "url": f"zip/{clave}"},
                    ],
                }
                return json.dumps({"success": True, "result": paquete}).encode()
            if url == f"csv/{clave}":
                # El recorrido real viene en Windows-1252.
                return contenidos[clave].encode("cp1252")
        raise AssertionError(f"URL inesperada: {url}")

    return falso


def test_obtener_consulta_la_api_de_ckan():
    falso = _descargador()
    resultado = buses.obtener(falso)
    assert resultado.resumen == {
        "trazados": 1 + 2 * len(trazados.LINEAS_IDE),
        "rutas": 3,
        "lineas": 2,
        "lineas_con_recorrido": 3,
        "paradas": 3,
        "paradas_descartadas": 2,
        "paradas_ide": 1,
        "gtfs": resultado.resumen["gtfs"],
    }
    assert resultado.resumen["gtfs"]["rutas"] == 1
    assert resultado.archivos["gtfs/cuenca-buses.zip"][:2] == b"PK"
    paradas = resultado.archivos["buses/paradas.geojson"]
    assert paradas["metadata"]["licencia"].startswith("Creative Commons Non-Commercial")
    lineas = resultado.archivos["buses/lineas.geojson"]
    assert lineas["features"][0]["properties"]["linea"] == "1"
    assert "2022" in lineas["metadata"]["nota"]
    for linea in trazados.LINEAS_IDE:
        de_ide = [f["properties"] for f in lineas["features"] if f["properties"]["linea"] == linea]
        assert [(p["sentido"], p["fuente"]) for p in de_ide] == [("ida", "ide"), ("retorno", "ide")]


def _publicadas(*lineas):
    return json.dumps({"features": [
        {"type": "Feature", "properties": {"linea": linea, "tipo": "linea", "sentido": sentido,
         "fuente": "ide", "hacia": sentido}, "geometry": {"type": "LineString",
         "coordinates": [[-79.0, -2.9], [-78.99, -2.89]]}}
        for linea in lineas for sentido in ("ida", "retorno")
    ]}).encode()  # fmt: skip


def test_si_la_ide_no_responde_usa_los_trazados_publicados(capsys):
    caida = urllib.error.URLError("ide.cuenca.gob.ec: [Errno 110] Connection timed out")
    resultado = buses.obtener(_descargador(caida, _publicadas(*trazados.LINEAS_IDE)))
    lineas = resultado.archivos["buses/lineas.geojson"]
    assert lineas["metadata"]["ide_sin_respuesta"] == list(trazados.LINEAS_IDE)
    for linea in trazados.LINEAS_IDE:
        de_ide = [f["properties"] for f in lineas["features"] if f["properties"]["linea"] == linea]
        assert [p["sentido"] for p in de_ide] == ["ida", "retorno"]
    assert "la IDE no responde" in capsys.readouterr().err


def test_si_la_ide_no_responde_y_no_hay_publicados_falla_con_el_error_de_la_ide():
    caida = urllib.error.URLError("ide.cuenca.gob.ec: timed out")
    with pytest.raises(urllib.error.URLError, match="ide.cuenca.gob.ec"):
        buses.obtener(_descargador(caida, urllib.error.URLError("sin red")))
    with pytest.raises(urllib.error.URLError, match="ide.cuenca.gob.ec"):
        buses.obtener(_descargador(caida, _publicadas("99")))


def test_un_error_de_datos_de_la_ide_no_se_tapa_con_los_publicados():
    with pytest.raises(urllib.error.HTTPError):
        buses.obtener(_descargador(
            urllib.error.HTTPError("u", 400, "Bad Request", None, None), _publicadas("4", "27")
        ))  # fmt: skip


def test_suma_las_paradas_de_la_ide_que_no_estan_en_el_portal():
    paradas = buses.obtener(_descargador()).archivos["buses/paradas.geojson"]
    nuevas = [f["properties"] for f in paradas["features"] if f["properties"]["fuente"] == "ide"]
    assert nuevas == [{
        "id": buses.ID_IDE + 8, "ubicacion": "CALLE LARGA INTERSECCION HUAYNA CAPAC",
        "nombre": "Calle Larga y Huayna Cápac", "fuente": "ide",
    }]  # fmt: skip
    assert paradas["metadata"]["ide"]["sumadas"] == 1
    assert paradas["metadata"]["ide"]["repetidas"] == 1
    assert "ide_sin_respuesta" not in paradas["metadata"]


def test_si_la_ide_no_responde_quedan_sus_paradas_publicadas(capsys):
    caida = urllib.error.URLError("ide.cuenca.gob.ec: timed out")

    def parada(identificador, lon, lat, fuente):
        return {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [lon, lat]},
            "properties": {"id": identificador, "ubicacion": "X", "nombre": "X", "fuente": fuente},
        }

    publicada = parada(buses.ID_IDE + 50, -79.03, -2.92, "ide")
    del_portal = parada(1, -79.0, -2.9, "portal")
    publicadas = json.dumps({"features": [publicada, del_portal]}).encode()
    falso = _descargador(paradas_ide=caida, paradas_publicadas=publicadas)
    paradas = buses.obtener(falso).archivos["buses/paradas.geojson"]
    ids = [f["properties"]["id"] for f in paradas["features"]]
    assert ids[-1] == buses.ID_IDE + 50 and 1 not in ids[2:]
    assert paradas["metadata"]["ide_sin_respuesta"] is True
    assert "la IDE no responde" in capsys.readouterr().err


def test_paradas_de_la_ide_con_datos_rotos_fallan():
    with pytest.raises(ValueError):
        buses.parsear_paradas_ide(b'{"error": "capa no encontrada"}')


def test_los_trazados_que_faltan_dicen_que_fuente_falta():
    lineas = buses.obtener(_descargador()).archivos["buses/lineas.geojson"]
    pendientes = lineas["metadata"]["trazados_pendientes"]
    nombradas = {linea for p in pendientes for linea in p["lineas"]}
    assert {"100", "18", "1", "5", "10", "13", "14", "23", "26"} <= nombradas
    assert all(p["falta"] and p["que"] for p in pendientes)
