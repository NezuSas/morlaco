import json

from morlaco.sources import nearby


def test_geographic_recovers_broken_formats_and_drops_what_is_not_cuenca():
    # Real formats from the portal's CSV files.
    assert nearby.geographic("-291,509", "-7,903,771") == (-79.03771, -2.91509)
    assert nearby.geographic("-2.899.263", "-78.998.809") == (-78.998809, -2.899263)
    assert nearby.geographic("-2.8894620992847764", " -78.98729487116421") == (
        -78.98729487116421,
        -2.8894620992847764,
    )
    # A longitude with a missing digit: it falls outside the city.
    assert nearby.geographic("-2.899.263", "-79.754.714") is None
    assert nearby.geographic("ND", "ND") is None
    # Markets use a tighter box: -79.105738 is inside the canton but not the city.
    assert nearby.geographic("-2.893.465", "-79.105.738") is not None
    assert nearby.geographic("-2.893.465", "-79.105.738", nearby.MARKETS_BOX) is None


def test_from_utm_with_and_without_thousands_separators():
    lon, lat = nearby.from_utm("722.710.848", "9.677.643.489")
    assert round(lon, 3) == -78.996 and round(lat, 3) == -2.915
    assert nearby.from_utm("728850", "9682300") is not None
    assert nearby.from_utm("ND", "ND") is None
    assert nearby.from_utm("1", "2") is None


def test_schedule_is_readable_in_both_languages():
    assert nearby.schedule("08H00-18H00") == {"es": "De 08:00 a 18:00", "en": "08:00 to 18:00"}
    assert nearby.schedule("LUNES A VIERNES / 08:00 a 16:45") == {
        "es": "Lunes a viernes, de 08:00 a 16:45",
        "en": "Monday to Friday, 08:00 to 16:45",
    }
    assert nearby.schedule("365 DIAS 24/7")["es"] == "Todos los días, las 24 horas"
    assert nearby.schedule("CONEXION A DISPOSITIVOS 2 HORAS CADA 24 HORAS") == {
        "es": "Conexión de 2 horas cada 24 horas",
        "en": "2 hours of connection every 24 hours",
    }
    assert nearby.schedule("ND") is None


def _street(name, coordinates):
    return {
        "type": "Feature",
        "properties": {"nombre": name, "otros_nombres": []},
        "geometry": {"type": "MultiLineString", "coordinates": [coordinates]},
    }


# A toy grid: two streets running east-west and two north-south.
STREETS = [
    _street("Mariscal Lamar", [[-79.010, -2.8950], [-79.000, -2.8950]]),
    _street("Mariscal Sucre", [[-79.010, -2.8975], [-79.000, -2.8975]]),
    _street("Padre Aguirre", [[-79.006, -2.8930], [-79.006, -2.9000]]),
    _street("Benigno Malo", [[-79.004, -2.8930], [-79.004, -2.9000]]),
]


def test_locate_corner_with_a_typo_and_repeated_words():
    lon, lat = nearby.locate_corner("MARISCAL SUCRE Y PADRE AGUIRRE AGUIRRE", STREETS)
    assert round(lon, 3) == -79.006 and round(lat, 4) == -2.8975
    # "MARICAL" is a typo, but only Mariscal Lamar fits "Lamar".
    lon, lat = nearby.locate_corner("MARICAL LAMAR Y BENIGNO MALO MALO", STREETS)
    assert round(lon, 3) == -79.004 and round(lat, 4) == -2.895
    assert nearby.locate_corner("PADRE AGUIRRE Y BENIGNO MALO", STREETS) is None  # parallel
    assert nearby.locate_corner("UNA SOLA CALLE", STREETS) is None


def test_markets_with_a_broken_longitude_are_located_by_their_corner():
    text = (
        "nombre,direccion,horario,latitud,longitud\n"
        "PLAZA DE FLORES,MARISCAL SUCRE Y PADRE AGUIRRE AGUIRRE,08H00-18H00,-2.897.758,-79.566.913\n"
        "PLAZA PERDIDA,CALLE INEXISTENTE Y OTRA,08H00-18H00,-2.897.758,-79.566.913\n"
    )
    points, discarded = nearby.parse_markets(text, STREETS)
    assert discarded == 1
    (flowers,) = points
    assert flowers["properties"]["nombre"] == "Plaza de Flores"
    assert flowers["properties"]["direccion"] == "Mariscal Sucre y Padre Aguirre"
    assert flowers["properties"]["horario"]["es"] == "De 08:00 a 18:00"
    assert [round(c, 4) for c in flowers["geometry"]["coordinates"]] == [-79.006, -2.8975]


def test_guard_posts_give_one_point_per_post():
    text = (
        "destacamento,direccion,telefono,latitud,longitud,horario\n"
        "BANIOS,CALLE ALFONSO CARRION,074150991,-2.921685979623302,-79.06537630120978,LUNES A DOMINGO / 08:00 a 17:00\n"
        "CONSEJO,SANTIAGO CARRASCO SN,074150991,-2.91172,-79.00203,LUNES A VIERNES / 08:00 a 16:45\n"
        "CONSEJO,SANTIAGO CARRASCO SN,074150991,-2.91172,-79.00203,HORARIO 24/7\n"
    )
    points, discarded = nearby.parse_guard_posts(text)
    assert discarded == 0
    assert [p["properties"]["nombre"] for p in points] == ["Baños", "Consejo"]
    assert points[1]["properties"]["horario"]["es"] == "Todos los días, las 24 horas"
    assert points[1]["properties"]["direccion"] == "Santiago Carrasco"


def test_fetch_joins_the_four_layers():
    csvs = {
        "wifi": 'ITEM,TIPO,NOMBRE,DIRECCION,LATITUD,LONGITUD,HORARIO\n1,ZONA WIFI "AMOR POR CUENCA_ETAPA",5AP,AV. DE LAS AMERICAS Y NICOLAS DE ROCHA,"-291,509","-7,903,771",CONEXION A DISPOSITIVOS 2 HORAS CADA 24 HORAS\n',
        "mercados": "nombre,direccion,horario,latitud,longitud\nPLAZA ROTARY,VARGAS MACHUCA Y SANGURIMA,08H00-18H00,-2.89501,-78.999853\n",
        "pilas": "CODIGO,ESTABLECIMIENTO,DIRECCION,TELEFONO,PROGRAMAS,X,Y\n1000,ETAPA GAPAL,DIEZ DE AGOSTO ND Y PAUCARBAMBA,4097744,REC DE PILAS USADAS,722.710.848,9.677.643.489\n",
        "guardia": "destacamento,direccion,telefono,latitud,longitud,horario\nBARRANCO,PASEO TRES DE NOVIEMBRE,074150991,-2.9015922107041985,-79.00517108650737,LUNES A DOMINGO / 08:00 a 17:00\n",
    }
    by_id = {v: k for k, v in nearby.DATASET_CATALOG.items()}

    def download(url):
        if url == nearby.STREETS:
            return json.dumps({"type": "FeatureCollection", "features": STREETS}).encode()
        if "package_show" in url:
            key = by_id[url.split("id=")[1]]
            resource = {
                "format": "CSV",
                "url": f"https://csv/{key}",
                "name": f"{key}.csv",
                "created": "2026",
            }
            return json.dumps(
                {"success": True, "result": {"name": key, "title": key, "resources": [resource]}}
            ).encode()
        return csvs[url.rsplit("/", 1)[1]].encode()

    result = nearby.NearbyPlacesSource(download).fetch()
    data = result.files["ciudad/cerca.geojson"]
    assert result.summary == {"wifi": 1, "mercados": 1, "pilas": 1, "guardia": 1}
    assert data["metadata"]["fuentes"]["wifi"]["fecha"] == "2026"
    assert sorted(f["properties"]["tipo"] for f in data["features"]) == [
        "guardia",
        "mercado",
        "pilas",
        "wifi",
    ]
    wifi = next(f for f in data["features"] if f["properties"]["tipo"] == "wifi")
    assert wifi["properties"]["nombre"] == "Av. de las Américas y Nicolás de Rocha"
    assert wifi["properties"]["red"] == "Amor por Cuenca ETAPA"
    batteries = next(f for f in data["features"] if f["properties"]["tipo"] == "pilas")
    assert batteries["properties"]["direccion"] == "Diez de Agosto y Paucarbamba"


def test_an_address_without_the_typos_of_the_source():
    assert nearby._address("SIMON BOLIVAR ESQ Y CRNELVARGAS MACHUCA") == (
        "Simón Bolívar y Coronel Vargas Machuca"
    )
    assert nearby._address("GRALJOSE MARIA URBINA") == "General José María Urbina"
    assert nearby._address("DEL BATAN S7N Y UNIDAD NACIONAL") == "Del Batán y Unidad Nacional"
    assert nearby._address("PASEO 3 DE NOVIEMBRE Y PIO XII") == "Paseo 3 de Noviembre y Pío XII"
