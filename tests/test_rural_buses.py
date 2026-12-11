import urllib.error

import pymupdf
import pytest

from morlaco.sources import rural_buses


def _pdf(*pages):
    """A PDF with a page per list of (x, y, text)."""
    document = pymupdf.open()
    for texts in pages:
        page = document.new_page()
        for x, y, text in texts:
            page.insert_text((x, y), text, fontsize=10)
    content = document.tobytes()
    document.close()
    return content


def _with_bullets(outbound, way_back, title="LÍNEA Nulti"):
    """A stops PDF like SIR's: two bulleted columns."""
    texts = [(40, 60, "IDA"), (320, 60, "REGRESO")]
    for column, x in ((outbound, 40), (way_back, 320)):
        y = 90
        for stop in column:
            for i, text_row in enumerate(stop.split("\n")):
                if i == 0:
                    texts.append((x, y, "•"))
                texts.append((x + 30 if i == 0 else x, y, text_row))
                y += 14
    texts.append((40, 780, title))
    return _pdf(texts)


# A real piece of the page (May 2024), with its Windows-1252 encoding.
PAGE = """
<h2><strong>Lancomtri</strong></h2>
<p><strong><img src="/images/bus.png" /> <span><span>64</span> Unidades</span></strong></p>
<p><strong><span>LINEA 5</span></strong></p>
<p><a href="/images/L5-Ruta_compressed.pdf" class="btn"><strong>RUTA</strong></a>
<a href="/images/Paradas/L5.pdf" class="btn"><strong>PARADAS</strong></a></p>
<p><strong><span>LINEA Nulti</span></strong></p>
<p><a href="/images/LNulti_compressed.pdf" class="btn"> <strong>RUTA</strong></a>
<a href="/images/Paradas/LNulti.pdf" class="btn"><strong>PARADAS</strong></a></p>
<h2><strong>Urbadiez</strong></h2>
<p><strong>39</strong>&nbsp;Unidades</p>
<p><strong>LINEA Coraz\xf3n</strong></p>
<p><a href="/images//LCORAZON.pdf" class="btn"><strong>RUTA</strong></a>
<a href="/images/Paradas/LCorazon.pdf" class="btn"><strong>PARADAS</strong></a></p>
<p><strong>LINEA Nero</strong></p>
<p><a href="/Documents/Paradas/LINEA6.pdf" class="btn"><strong>PARADAS</strong></a></p>
<h2><strong>Tomebamba</strong></h2>
<p><strong>LINEA Gruta</strong></p>
<p><a href="/images/LGRUTA.pdf" class="btn"><strong>RUTA</strong></a>
<a href="/Documents/Paradas/LINEATURI.pdf" class="btn"><strong>PARADAS</strong></a></p>
<p><a href="/images/LINEATURI.PNG" class="btn">RUTA</a></p>
<p><strong>LINEA Ucubamba</strong></p>
<p><a href="/Documents/Paradas/LINEATURI.pdf" class="btn"><strong>PARADAS</strong></a></p>
""".encode("cp1252")


def test_parse_page_reads_companies_lines_and_pdfs():
    lines = rural_buses.parse_page(PAGE)
    assert [x.line for x in lines] == ["5", "Nulti", "Corazón", "Nero", "Gruta", "Ucubamba"]
    nulti = lines[1]
    assert nulti.company == "Lancomtri" and nulti.units == 64
    assert nulti.route_pdf == "https://sircuenca.com/images/LNulti_compressed.pdf"
    assert nulti.stops_pdf == "https://sircuenca.com/images/Paradas/LNulti.pdf"
    corazon = lines[2]
    assert corazon.company == "Urbadiez" and corazon.units == 39
    # The double slashes of the link do not reach the URL.
    assert corazon.route_pdf == "https://sircuenca.com/images/LCORAZON.pdf"
    assert lines[3].route_pdf is None


def test_rural_lines_are_the_ones_without_a_number():
    assert rural_buses.is_rural("Nulti") and rural_buses.is_rural("Monay - Paccha")
    assert not rural_buses.is_rural("5") and not rural_buses.is_rural("13 Tejar")
    assert not rural_buses.is_rural("1B")


def test_bulleted_stops_in_two_columns():
    pdf = _with_bullets(
        ["CEMENTERIO MUNICIPAL", "NUNEZ DE BONILLA", "GONZALES SUAREZ Y PASEO DE LOS\nCANARIS"],
        ["CENTRO DE SALUD", "ESCUELA CAROLINA DE FEBRES CORDE-\nRO", "LA Y"],
    )
    stops = rural_buses.read_stops(pdf)
    assert stops["ida"] == [
        "Cementerio Municipal",
        "Núñez de Bonilla",
        "González Suárez y Paseo de los Cañaris",
    ]
    # A hyphenated name is joined without a space; «LA Y» is the junction.
    assert stops["regreso"] == ["Centro de Salud", "Escuela Carolina de Febres Cordero", "La Y"]


def test_stops_in_a_table_with_codes():
    pdf = _pdf(
        [
            (85, 75, "LINEA EL CARMEN"),
            (150, 105, "IDA"),
            (390, 105, "REGRESO"),
            (46, 130, "496 PAN DE AZUCAR"),
            (289, 130, "1589 MARIA AUXILIADORA"),
            (46, 145, "532 CIUDADELA DEL SINDICATO DE CONSEJO"),
            (46, 158, "PROVINCIAL"),
            (289, 158, "1701 9 DE OCTUBRE"),
        ]
    )
    stops = rural_buses.read_stops(pdf)
    assert stops["ida"] == ["Pan de Azúcar", "Ciudadela del Sindicato de Consejo Provincial"]
    # «9 de Octubre» starts with a number, but the code comes before it.
    assert stops["regreso"] == ["María Auxiliadora", "9 de Octubre"]


def test_stops_with_an_empty_return_column():
    pdf = _pdf([(31, 80, "IDA"), (307, 80, "REGRESO"), (33, 110, "•"), (69, 110, "TERMINAL")])
    assert rural_buses.read_stops(pdf) == {"ida": ["Terminal"], "regreso": []}


def _route_sheet(title, path_rows, schedule=""):
    texts = [(40, 40, "HORARIO"), (40, 60, "CEMENTERIO"), (40, 700, f"LÍNEA {title}")]
    y = 715
    for text_row in path_rows:
        texts.append((40, y, text_row))
        y += 15
    for text_row in schedule.split("\n") if schedule else []:
        texts.append((40, y, text_row))
        y += 15
    return texts


def test_route_with_path_and_timetable():
    pdf = _pdf(
        _route_sheet(
            "LA RAYA",
            ["LA RAYA - CHOLA", "CUENCANA"],
            "Lunes a Viernes\n7:15 a 19:05\nSábados\n6:15 a 14:30",
        ),
        _route_sheet("LA RAYA", ["CHOLA CUENCANA", "- LA RAYA"], "Domingos\n7:05 a 13:45"),
    )
    directions = rural_buses.read_route(pdf, "La Raya")
    assert directions == [
        {
            "recorrido": "La Raya – Chola Cuencana",
            "horarios": {
                "lunes_viernes": {"primer_bus": "07:15", "ultimo_bus": "19:05"},
                "sabados": {"primer_bus": "06:15", "ultimo_bus": "14:30"},
            },
        },
        {
            "recorrido": "Chola Cuencana – La Raya",
            "horarios": {"domingos": {"primer_bus": "07:05", "ultimo_bus": "13:45"}},
        },
    ]


def test_route_discards_pages_of_another_line_and_unreadable_ones():
    pdf = _pdf(
        _route_sheet("CORPANCHE", ["CHECA - CORPANCHE", "IDA Y VUELTA"]),
        _route_sheet("12", ["BAÑOS - QUINTA", "CHICA"], "Lunes a Viernes\n05:40 a 22:05"),
        _route_sheet("GUALALCAY", ["GUALALCAY - FERIA LIBRE", "B50000"]),
    )
    assert rural_buses.read_route(pdf, "Corpanche") == [
        {"recorrido": "Checa – Corpanche", "horarios": {}}
    ]
    # A second row with numbers is not part of the path.
    assert rural_buses.read_route(pdf, "Gualalcay") == [
        {"recorrido": "Gualalcay – Feria Libre", "horarios": {}}
    ]
    # A sheet with only the map and the slogan gives nothing.
    assert (
        rural_buses.read_route(
            _pdf(_route_sheet("TURI", ["“TRABAJAMOS PARA MEJORAR DÍA A DÍA”"])), "Turi"
        )
        == []
    )


def test_recognizes_the_title_even_if_it_differs():
    assert rural_buses.is_this_line("LA CÁRCEL", "Cárcel")
    assert rural_buses.is_this_line("BAGUANCHI DEL VALLLE", "Baguanchi del Valle")
    assert rural_buses.is_this_line("EL CARMEN", "Carmen")
    assert not rural_buses.is_this_line("12", "Corpanche")
    assert not rural_buses.is_this_line("CHAULLABAMBA", "Capulispamba")


def _downloader(extra=None):
    files = {
        rural_buses.PAGE: PAGE,
        "https://sircuenca.com/images/LNulti_compressed.pdf": _pdf(
            _route_sheet("NULTI", ["CEMENTERIO -", "NULTI"], "Lunes a Viernes\n06:30 a 19:40")
        ),
        "https://sircuenca.com/images/Paradas/LNulti.pdf": _with_bullets(["CEMENTERIO"], ["NULTI"]),
        "https://sircuenca.com/images/LCORAZON.pdf": _pdf(_route_sheet("CORAZÓN", [])),
        "https://sircuenca.com/images/Paradas/LCorazon.pdf": _with_bullets(
            ["CINCO ESQUINAS"], ["TERMINAL"], "LÍNEA Corazón"
        ),
        "https://sircuenca.com/Documents/Paradas/LINEA6.pdf": _with_bullets(
            ["IGLESIA DEL SALADO"], ["9 DE OCTUBRE"], "LINEA 6"
        ),
        "https://sircuenca.com/images/LGRUTA.pdf": _pdf(
            _route_sheet("GRUTA", ["GRUTA - FERIA LIBRE"])
        ),
        **(extra or {}),
    }
    requested = []

    def download(url):
        requested.append(url)
        value = files[url]
        if isinstance(value, Exception):
            raise value
        return value

    return download, requested


def test_fetch_only_rural_lines_and_no_pdf_of_another_line():
    download, requested = _downloader()
    result = rural_buses.RuralBusesSource(download).fetch()
    data = result.files["buses/parroquiales.json"]
    lines = {x["linea"]: x for x in data["lineas"]}
    # The 5 is urban: it is in buses/rutas.json and its PDFs are not even downloaded.
    assert list(lines) == ["Corazón", "Gruta", "Nero", "Nulti", "Ucubamba"]
    assert not any("L5" in u for u in requested)
    nulti = lines["Nulti"]
    assert nulti["empresa"] == "Lancomtri" and nulti["unidades_empresa"] == 64
    assert nulti["sentidos"] == [
        {
            "recorrido": "Cementerio – Nulti",
            "horarios": {"lunes_viernes": {"primer_bus": "06:30", "ultimo_bus": "19:40"}},
        }
    ]
    assert nulti["paradas"] == {"ida": ["Cementerio"], "regreso": ["Nulti"]}
    # Nero links the stops of line 6, and Gruta and Ucubamba the same PDF: not used.
    assert lines["Nero"]["paradas"] == {"ida": [], "regreso": []}
    assert lines["Nero"]["pdf_paradas"] is None
    assert lines["Gruta"]["paradas"] == {"ida": [], "regreso": []}
    assert lines["Gruta"]["sentidos"][0]["recorrido"] == "Gruta – Feria Libre"
    reasons = {d["linea"]: d["motivo"] for d in data["metadata"]["pdf_descartados"]}
    assert reasons["Nero"] == "el PDF de paradas es de la línea 6"
    assert "varias líneas" in reasons["Gruta"] and "varias líneas" in reasons["Ucubamba"]
    assert "https://sircuenca.com/Documents/Paradas/LINEATURI.pdf" not in requested
    assert result.summary == {"lineas": 5, "con_horario": 1, "con_paradas": 2}


def test_fetch_skips_a_pdf_that_no_longer_exists():
    url = "https://sircuenca.com/images/Paradas/LCorazon.pdf"
    download, _ = _downloader({url: urllib.error.HTTPError(url, 404, "no", None, None)})
    data = rural_buses.RuralBusesSource(download).fetch().files["buses/parroquiales.json"]
    assert data["metadata"]["pdf_no_disponibles"] == [url]
    corazon = next(x for x in data["lineas"] if x["linea"] == "Corazón")
    assert corazon["paradas"] == {"ida": [], "regreso": []}


def test_fetch_does_not_hide_server_errors():
    url = "https://sircuenca.com/images/Paradas/LCorazon.pdf"
    download, _ = _downloader({url: urllib.error.HTTPError(url, 503, "caído", None, None)})
    with pytest.raises(urllib.error.HTTPError):
        rural_buses.RuralBusesSource(download).fetch()


def test_fetch_fails_if_the_page_changes_and_has_no_lines():
    with pytest.raises(ValueError):
        rural_buses.RuralBusesSource(lambda url: b"<html>Mantenimiento</html>").fetch()
