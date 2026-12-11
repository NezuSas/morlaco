import io
import json
import zipfile

import pytest
import shapefile

from morlaco.geo import utm_to_geographic
from morlaco.sources import route_shapes

PRJ = (
    'PROJCS["WGS_1984_UTM_Zone_17S",GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",'
    'SPHEROID["WGS_1984",6378137,298.257223563]]],PROJECTION["Transverse_Mercator"]]'
)


def test_utm_to_geographic_matches_pyproj():
    # Reference values computed with pyproj (EPSG:32717 -> EPSG:4326).
    lon, lat = utm_to_geographic(721950.0, 9679500.0)
    assert lon == pytest.approx(-79.00325951, abs=1e-8)
    assert lat == pytest.approx(-2.89786975, abs=1e-8)
    lon, lat = utm_to_geographic(500000.0, 9000000.0)
    assert lon == pytest.approx(-81.0, abs=1e-8)
    assert lat == pytest.approx(-9.04656246, abs=1e-8)


@pytest.mark.parametrize(
    ("record", "expected"),
    [
        (
            {"linename": "7", "name": "L7 Mall del Rio", "direction": ">", "empresa": "UNCOMETRO"},
            {"linea": "7", "tipo": "linea", "hacia": "Mall del Río", "sentido": "ida"},
        ),
        (
            {"linename": "11B", "name": "L11B San Pedro", "direction": "<", "empresa": "TOMEBAMBA"},
            {"linea": "11B", "tipo": "linea", "hacia": "San Pedro", "sentido": "retorno"},
        ),
        (
            {
                "linename": "RUTA TRANVIA",
                "name": "T1 Control Sur",
                "direction": "<",
                "empresa": "SIT",
            },
            {"linea": "Tranvía", "tipo": "tranvia", "hacia": "Control Sur", "sentido": "retorno"},
        ),
        (
            {
                "linename": "Alimentador Banos",
                "name": "A1 Banos",
                "direction": "<",
                "empresa": "SIT",
            },
            {"linea": "A1", "tipo": "alimentador", "hacia": "Baños", "sentido": "retorno"},
        ),
        (
            {
                "linename": "10",
                "name": "ALARGUE IDAN BIBIN",
                "direction": "",
                "empresa": "UNCOMETRO",
            },
            {"linea": "10", "tipo": "alargue", "hacia": "Bibin", "sentido": "ida"},
        ),
        (
            {
                "linename": "1",
                "name": "ALARGUE RETORNO MARIANZA",
                "direction": "<",
                "empresa": "SIT",
            },
            {"linea": "1", "tipo": "alargue", "hacia": "Marianza", "sentido": "retorno"},
        ),
    ],
)
def test_describe_reads_line_kind_destination_and_direction(record, expected):
    description = route_shapes.describe(record)
    assert {k: description[k] for k in expected} == expected


def test_describe_fails_with_an_unknown_name():
    with pytest.raises(ValueError):
        route_shapes.describe({"linename": "?", "name": "Ruta rara", "direction": ">"})


def _shapefile_zip(records):
    shp, shx, dbf = io.BytesIO(), io.BytesIO(), io.BytesIO()
    writer = shapefile.Writer(
        shp=shp, shx=shx, dbf=dbf, shapeType=shapefile.POLYLINE, encoding="utf-8"
    )
    for field_name in ("linename", "name", "direction", "length", "empresa"):
        writer.field(field_name, "C", size=60)
    for points, values in records:
        writer.line([points])
        writer.record(**values)
    writer.close()
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as file:
        file.writestr("Red_transporte.shp", shp.getvalue())
        file.writestr("Red_transporte.shx", shx.getvalue())
        file.writestr("Red_transporte.dbf", dbf.getvalue())
        file.writestr("Red_transporte.cpg", "UTF-8")
        file.writestr("Red_transporte.prj", PRJ)
    return output.getvalue()


def test_parse_shapefile_converts_and_sorts():
    content = _shapefile_zip(
        [
            (
                [(721000.0, 9679000.0), (721500.0, 9679000.0), (722000.0, 9679000.0)],
                {
                    "linename": "1",
                    "name": "ALARGUE IDA MARIANZA",
                    "direction": ">",
                    "length": "1.9km",
                    "empresa": "SIT",
                },
            ),
            (
                [(721000.0, 9679000.0), (721000.0, 9680000.0), (722000.0, 9680000.0)],
                {
                    "linename": "1",
                    "name": "L1 Kennedy",
                    "direction": ">",
                    "length": "20.899km",
                    "empresa": "SIT",
                },
            ),
        ]
    )
    line, extension = route_shapes.parse_shapefile(content)
    assert line["properties"]["tipo"] == "linea"
    assert line["properties"]["longitud_km"] == 20.899
    assert line["geometry"]["type"] == "LineString"
    lon, lat = line["geometry"]["coordinates"][0]
    assert -79.1 < lon < -78.9 and -3.0 < lat < -2.8
    # The extension's three points are in a straight line: simplifying leaves the ends.
    assert len(extension["geometry"]["coordinates"]) == 2


def test_parse_shapefile_requires_utm_17_south():
    content = _shapefile_zip(
        [
            (
                [(0.0, 0.0), (1.0, 1.0)],
                {"linename": "1", "name": "L1 X", "direction": ">", "length": "", "empresa": ""},
            )
        ]
    )
    another = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(content)) as original,
        zipfile.ZipFile(another, "w") as copy,
    ):
        for name in original.namelist():
            data = original.read(name)
            copy.writestr(
                name, b'PROJCS["WGS_1984_UTM_Zone_18N"]' if name.endswith(".prj") else data
            )
    with pytest.raises(ValueError):
        route_shapes.parse_shapefile(another.getvalue())


def test_latest_zip_picks_the_newest_one_with_geometry():
    package = {
        "resources": [
            {
                "format": "ZIP",
                "name": "GADCuenca_RutasTransporteGeo_2022Septiembre.zip",
                "created": "2022",
                "url": "geo",
            },
            {"format": "ZIP", "name": "otro.zip", "created": "2026", "url": "otro"},
            {"format": "CSV", "name": "rutas.csv", "created": "2026", "url": "csv"},
        ]
    }
    assert route_shapes.latest_zip(package)["url"] == "geo"
    with pytest.raises(ValueError):
        route_shapes.latest_zip({"name": "x", "resources": []})


def _ide(name, arrow, points):
    return {
        "type": "Feature",
        "properties": {"linename": "4", "name": name, "direction": arrow,
                       "length": "16.856km", "empresa": "SIT"},
        "geometry": {"type": "MultiLineString", "coordinates": [points]},
    }  # fmt: skip


def test_parse_ide_and_replace_the_line():
    straight = [[-79.04, -2.92], [-79.02, -2.91], [-79.0, -2.9]]
    layer = json.dumps({"features": [
        _ide("L4 Terminal Terrestre", ">", straight),
        _ide("L4 Plataforma Narancay", "<", straight[::-1]),
    ]}).encode()  # fmt: skip
    new_features = route_shapes.parse_ide(layer)
    assert [(f["properties"]["sentido"], f["properties"]["hacia"]) for f in new_features] == [
        ("ida", "Terminal Terrestre"),
        ("retorno", "Plataforma Narancay"),
    ]
    # Three points in a straight line: a LineString with the ends is left.
    assert new_features[0]["geometry"] == {
        "type": "LineString",
        "coordinates": [straight[0], straight[-1]],
    }
    assert new_features[0]["properties"]["fuente"] == "ide"

    def published(line, kind, direction):
        return {"properties": {"linea": line, "tipo": kind, "sentido": direction, "hacia": "x"}}

    before = [published("4", "linea", "ida"), published("4", "linea", "retorno"),
             published("4", "alargue", "ida"), published("1", "linea", "ida")]  # fmt: skip
    after = route_shapes.replace_lines(before, new_features)
    assert len(after) == 4
    assert [f["properties"].get("fuente") for f in after if f["properties"]["linea"] == "4"
            and f["properties"]["tipo"] == "linea"] == ["ide", "ide"]  # fmt: skip
    assert published("4", "alargue", "ida") in after  # extensions stay
    with pytest.raises(ValueError, match="ida y el retorno"):
        route_shapes.replace_lines(before, new_features[:1])
    url = route_shapes.ide_url("4")
    assert "typeNames=ide%3Admt_linea4" in url and "EPSG%3A4326" in url


def _line(line, kind, direction, toward, coords):
    return {
        "type": "Feature",
        "properties": {"linea": line, "tipo": kind, "sentido": direction, "hacia": toward},
        "geometry": {"type": "LineString", "coordinates": coords},
    }


def _street(name, coords):
    geometry = {"type": "LineString", "coordinates": coords}
    return {"properties": {"nombre": name}, "geometry": geometry}


# The line runs along Camino del Tejar (lat -2.880) to lon -79.030 and turns south there.
_TEJAR = [[-79.020, -2.880], [-79.030, -2.880]]
_LINE = _line("8", "linea", "ida", "San Joaquín", [*_TEJAR, [-79.030, -2.890]])
# The extension starts 1.1 km further west, at the end of Camino del Tejar, heading north.
_EXTENSION = _line("8", "alargue", "ida", "Dolorosa", [[-79.040, -2.880], [-79.040, -2.870]])


def test_join_extensions_stays_on_the_same_street():
    streets = {
        "features": [
            _street("Camino del Tejar", [*_TEJAR, [-79.035, -2.8805], [-79.040, -2.880]]),
            # A barely shorter shortcut that takes two changes of street.
            _street("Del Yugo", [[-79.030, -2.880], [-79.035, -2.8795]]),
            _street("Los Hornos", [[-79.035, -2.8795], [-79.040, -2.880]]),
        ]
    }
    features, joined = route_shapes.join_extensions([_LINE, _EXTENSION], streets)
    extension = features[1]
    assert joined and joined[0].startswith("8 ida Dolorosa")
    assert 1000 < extension["properties"]["union_calles_m"] < 1300
    coords = extension["geometry"]["coordinates"]
    assert [-79.035, -2.8805] in coords, "it follows Camino del Tejar, not the shortcut"
    assert coords[-1] == [-79.040, -2.870]  # and goes on with the extension itself
    assert features[0] is _LINE


def test_join_extensions_leaves_joined_ones_and_invents_no_long_stretch():
    touching = _line("8", "alargue", "ida", "El Rosal", [[-79.030, -2.890], [-79.030, -2.900]])
    far = _line("8", "alargue", "ida", "Yunga", [[-79.090, -2.880], [-79.090, -2.870]])
    # A single street of 6.7 km: more than what gets joined.
    streets = {"features": [_street("Camino del Tejar", [[-79.030, -2.880], [-79.090, -2.880]])]}
    features, joined = route_shapes.join_extensions([_LINE, touching, far], streets)
    assert joined == []
    assert features[1] is touching and features[2] is far


def _line_feature(line, toward, direction, *points):
    return {
        "type": "Feature",
        "properties": {"linea": line, "tipo": "linea", "hacia": toward, "sentido": direction},
        "geometry": {"type": "LineString", "coordinates": [list(p) for p in points]},
    }


HOSPITAL, RACAR = (-78.96082, -2.89239), (-79.03625, -2.85471)
CENTENARIO, SAN_PEDRO = (-79.00643, -2.90265), (-78.99838, -2.94478)


def test_correct_shapes_fixes_the_known_mistakes():
    features, corrected = route_shapes.correct_shapes(
        [
            _line_feature("16", "Hospital del Río", "ida", HOSPITAL, RACAR),
            _line_feature("16", "Racar", "retorno", RACAR, HOSPITAL),
            _line_feature("11B", "Centenario", "retorno", CENTENARIO, SAN_PEDRO),
            _line_feature("31", "La Raya", "retorno", (-78.99324, -2.89665), (-78.95098, -2.83318)),
        ]
    )
    found = {
        (f["properties"]["linea"], f["properties"]["sentido"]): (
            f["properties"]["hacia"],
            tuple(f["geometry"]["coordinates"][-1]),
        )
        for f in features
    }
    assert found == {
        ("16", "ida"): ("Hospital del Río", HOSPITAL),
        ("16", "retorno"): ("Racar", RACAR),
        ("11B", "ida"): ("Centenario", CENTENARIO),
        ("31", "retorno"): ("Llacao", (-78.95098, -2.83318)),
    }
    assert len(corrected) == 4


def test_a_correction_stops_applying_when_the_source_is_fixed():
    fixed = [
        _line_feature("11B", "Centenario", "ida", SAN_PEDRO, CENTENARIO),
        _line_feature("16", "Hospital del Río", "ida", RACAR, HOSPITAL),
        _line_feature("16", "Racar", "retorno", HOSPITAL, RACAR),
        _line_feature("31", "Llacao", "retorno", (-78.99324, -2.89665), (-78.95098, -2.83318)),
        _line_feature("33", "La Raya", "retorno", (-78.99324, -2.89665), (-78.94627, -2.79313)),
    ]
    features, corrected = route_shapes.correct_shapes(fixed)
    assert corrected == []
    assert all(f in fixed for f in features) and len(features) == len(fixed)
