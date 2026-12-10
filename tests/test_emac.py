import pytest

from morlaco.sources import emac

# Mimics the real structure of EMAC's KML: zones with name and description, and one zone (5)
# whose name and frequency are only in the extended data.
KML = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>Zonas de Recolección</name>
<Folder><name>Zona1</name>
  <Placemark><name>ZONA 1</name>
    <description>Lunes - Miércoles - Viernes HORARIO: 08h00 a 12h00</description>
    <Polygon><outerBoundaryIs><LinearRing><coordinates>
      -79.01,-2.90,0 -79.00,-2.90,0 -79.00,-2.89,0 -79.01,-2.90,0
    </coordinates></LinearRing></outerBoundaryIs>
    <innerBoundaryIs><LinearRing><coordinates>
      -79.006,-2.897,0 -79.004,-2.897,0 -79.004,-2.895,0
    </coordinates></LinearRing></innerBoundaryIs></Polygon>
  </Placemark>
</Folder>
<Folder><name>Zona5</name>
  <Placemark><name></name>
    <description><![CDATA[descripción: <br>fid: 1<br>DESCRIPCIO: ZONA 5]]></description>
    <ExtendedData>
      <Data name="DESCRIPCIO"><value>ZONA 5</value></Data>
      <Data name="FRECUENCIA"><value>Martes - Jueves - Sábado HORARIO: 20h00 a 24h00</value></Data>
    </ExtendedData>
    <Polygon><outerBoundaryIs><LinearRing><coordinates>
      -79.02,-2.91,0 -79.01,-2.91,0 -79.01,-2.92,0
    </coordinates></LinearRing></outerBoundaryIs></Polygon>
  </Placemark>
</Folder>
</Document></kml>""".encode()


def test_parse_frequency_monday_wednesday_friday():
    assert emac.parse_frequency("Lunes - Miércoles - Viernes HORARIO: 08h00 a 12h00") == {
        "dias": ["lunes", "miércoles", "viernes"],
        "dias_iso": [1, 3, 5],
        "desde": "08:00",
        "hasta": "12:00",
        "dia_reciclaje": "miércoles",
    }


def test_parse_frequency_without_accents_and_thursday_recycling():
    frequency = emac.parse_frequency("martes - jueves - sabado horario: 8h00 a 12h00")
    assert frequency["dias_iso"] == [2, 4, 6]
    assert frequency["desde"] == "08:00"
    assert frequency["dia_reciclaje"] == "jueves"


@pytest.mark.parametrize("text", ["Lunes y viernes", "HORARIO: 08h00 a 12h00"])
def test_parse_frequency_fails_if_incomplete(text):
    with pytest.raises(ValueError):
        emac.parse_frequency(text)


def test_parse_kml_reads_sorted_zones_with_their_schedule():
    zones = emac.parse_kml(KML)
    assert zones["type"] == "FeatureCollection"
    assert [z["properties"]["zona"] for z in zones["features"]] == [1, 5]

    zone5 = zones["features"][1]["properties"]
    assert zone5["nombre"] == "Zona 5"
    assert zone5["dias"] == ["martes", "jueves", "sábado"]
    assert (zone5["desde"], zone5["hasta"]) == ("20:00", "24:00")


def test_parse_kml_geometry_with_hole_and_closed_rings():
    zone1, zone5 = emac.parse_kml(KML)["features"]
    assert zone1["geometry"]["type"] == "Polygon"
    outer, hole = zone1["geometry"]["coordinates"]
    assert outer[0] == [-79.01, -2.9]
    assert hole[0] == hole[-1]  # the inner ring came open and gets closed
    assert zone5["geometry"]["coordinates"][0][0] == zone5["geometry"]["coordinates"][0][-1]


def test_fetch_uses_the_public_kml():
    requested = []

    def fake(url):
        requested.append(url)
        return KML

    result = emac.GarbageSource(fake).fetch()
    assert requested == [emac.KML_URL]
    assert result.summary == {"zonas": 2, "numeros": [1, 5], "calendarios": 2}
    assert list(result.files) == [
        "recoleccion/zonas.geojson",
        "recoleccion/calendarios/zona-1.ics",
        "recoleccion/calendarios/zona-5.ics",
    ]
    assert result.files["recoleccion/calendarios/zona-5.ics"].startswith("BEGIN:VCALENDAR")
