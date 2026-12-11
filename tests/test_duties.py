import json

import pymupdf
import pytest

from morlaco.sources import duties


def _table(*blocks, created="D:20251001143608-05'00'"):
    """A PDF like SIR's: a text box per line."""
    document = pymupdf.open()
    page = document.new_page(width=900, height=900)
    for i, block in enumerate(blocks):
        page.insert_text((40 + (i % 4) * 210, 60 + (i // 4) * 220), block, fontsize=9)
    document.set_metadata({"creationDate": created})
    content = document.tobytes()
    document.close()
    return content


L7 = """Línea 7
1° Turno
Trigales: 5:42
Mall del Río: 5:50
Último Turno
Inicio Trigales 19:15
Finalización M. del Río 20:15
Inicio M. del Río 19:08
Finalización Trigales 20:13"""

L13T = """Línea 13T
1° Turno
IESS: 6:08
Tejar: 6:00
Último Turno
Inicio IESS 19:00
Finalización Tejar 19:47
Inicio Tejar 19:24
Finalización IESS 20:09"""

L13M = """Línea 13M
1° Turno
IESS: 6:16
Mall Del Río: 6:04
Último Turno
Inicio IESS 19:20
Finalización M. del Río 20:10
Inicio M. del Río 19:10
Finalización IESS 20:00"""

NULTI = """Línea Nulti
1° Turno
Nulti: 6:00
Cementerio: 6:30
Último Turno
Inicio Nulti 17:50
Finalización Cementerio 18:20
Inicio Cementerio 19:10
Finalización Nulti 19:40"""

PACCHA = """Línea Paccha
1° Turno
La Dolorosa: 6:00
Cementerio: 6:35
Último Turno
Inicio La Dolorosa 18:25
Finalización Cementerio 19:00
Inicio Cementerio 19:25
Finalización La Dolorosa 20:05"""

SANTA_ROSA = """Línea Santa Rosa
1° Turno
Santa Rosa: 5:30
Tomás Ordóñez: 6:33
Último Turno
Inicio Santa Rosa 18:00
Finalización T. Ordóñez 18:55
Inicio Cementerio 19:00
Finalización Santa Rosa 20:00"""

TURI_SP = """Línea Turi SP
1° Turno
San Pedro: 6:00
Centenario: 6:25
Último Turno
Inicio San Pedro 18:45
Finalización Centenario 19:10
Inicio Centenario 18:50
Finalización San Pedro 19:15"""

L4 = """Línea 4
1° Turno
C. Ciudad de Cuenca: 5:52
Super Akí: 5:50
Último Turno
Inicio C.C. de Cuenca 19:47
Finalización P. Itinerante 20:28
Inicio Super Akí 19:09
Finalización C.C de Cuenca 19:53"""


def _route(line, direction, origin, destination, end="21:20"):
    day = {"inicio": "05:40", "fin": end, "intervalo_min": 8}
    return {"linea": line, "sentido": direction, "origen": origin, "destino": destination,
            "horarios": {"lunes_viernes": day}}  # fmt: skip


ROUTES = [
    _route("7", "ida", "TRIGALES ALTOS", "MALL DEL RIO"),
    _route("7", "retorno", "MALL DEL RIO", "TRIGALES ALTOS"),
    _route("13", "ida", "TEJAR", "IESS"),
    _route("13", "retorno", "IESS", "TEJAR"),
    _route("13B", "ida", "MALL DEL RIO", "IESS"),
    _route("13B", "retorno", "IESS", "MALL DEL RIO"),
    _route("29", "ida", "PACCHA", "TOMAS ORDONIEZ"),
    _route("29", "retorno", "CEMENTERIO", "PACCHA"),
    _route("34", "ida", "NULTI", "CEMENTERIO"),
    _route("34", "retorno", "CEMENTERIO", "NULTI"),
    _route("11B", "ida", "SAN PEDRO", "CENTENARIO"),
    _route("11B", "retorno", "CENTENARIO", "SAN PEDRO"),
    _route("4", "ida", "PLATAFORMA DE NARANCAY", "FERIA LIBRE"),
    _route("4", "retorno", "FERIA LIBRE", "PLATAFORMA DE NARANCAY"),
]


def test_finds_the_horarios_button():
    page = (
        b'<p><img src="/images/Comunicados/Comunicado10.png" /></p> '
        b'<a href="/images/Comunicados/Tablas_Octubre.pdf" class="btn btn-danger"> HORARIOS </a>'
    )
    assert duties.table_link(page) == "https://sircuenca.com/images/Comunicados/Tablas_Octubre.pdf"
    assert duties.table_link(b'<a href="/images/L5.pdf">RUTA</a>') is None


def test_reads_each_line_with_its_first_and_last_shift():
    created, lines = duties.read_table(_table(L7, NULTI))
    assert created == "2025-10-01"
    assert [x["nombre"] for x in lines] == ["7", "Nulti"]
    assert lines[0]["primer_bus"] == [
        {"desde": "Trigales", "hora": "05:42"},
        {"desde": "Mall del Río", "hora": "05:50"},
    ]
    assert lines[0]["ultimo_bus"] == [
        {"desde": "Trigales", "sale": "19:15", "hasta": "M. del Río", "llega": "20:15"},
        {"desde": "M. del Río", "sale": "19:08", "hasta": "Trigales", "llega": "20:13"},
    ]


def test_same_place_even_if_abbreviated_or_misspelled():
    assert duties.same_place("T. Ordóñez", "TOMAS ORDONIEZ")
    assert duties.same_place("Trigales", "TRIGALES ALTOS")
    assert duties.same_place("M. del Río", "MALL DEL RIO")
    assert duties.same_place("Balzay", "SAN JOSE DE BLAZAY")
    assert not duties.same_place("Cementerio", "CENTENARIO")
    assert not duties.same_place("Trigales", "")


def test_matches_by_number_by_terminals_and_by_name():
    _, lines = duties.read_table(_table(L7, L13T, L13M, NULTI, PACCHA, SANTA_ROSA, TURI_SP, L4))
    pairs = duties.LineMatcher(ROUTES).match(lines)
    assert pairs["7"] == "7" and pairs["4"] == "4"
    assert pairs["13T"] == "13" and pairs["13M"] == "13B"
    assert pairs["Nulti"] == "34" and pairs["Paccha"] == "29"
    assert pairs["Turi SP"] == "11B"
    # Santa Rosa shares with the 29 only two common terminals (T. Ordóñez and Cementerio):
    # the 29 is already Paccha by its name, so Santa Rosa is matched with nothing.
    assert "Santa Rosa" not in pairs


def test_the_last_bus_is_the_one_from_each_direction_terminal():
    _, (line,) = duties.read_table(_table(L7))
    shifts = duties.DirectionShifts(line)
    assert shifts.last_buses(ROUTES[:2]) == [("19:15", True), ("19:08", True)]
    # Without origin, by the destination: it leaves from the other terminal.
    without_origin = _route("7", "ida", "", "MALL DEL RIO")
    assert shifts.last_buses([without_origin]) == [("19:15", True)]
    # If no terminal matches, the later time.
    elsewhere = [_route("7", "ida", "BIBIN", "TIXAN"), _route("7", "retorno", "TIXAN", "BIBIN")]
    assert shifts.last_buses(elsewhere) == [("19:15", False), ("19:15", False)]


def _last_shifts(*shifts):
    keys = ("desde", "sale", "hasta")
    return {"ultimo_bus": [dict(zip(keys, shift, strict=True)) for shift in shifts]}


def _both(line, terminal_a, terminal_b):
    return [_route(line, "ida", terminal_a, terminal_b),
            _route(line, "retorno", terminal_b, terminal_a)]  # fmt: skip


def test_the_direction_is_known_by_where_the_bus_is_headed():
    # The 24's last bus to Miraflores leaves from Cochapamba, which is not a terminal.
    line = _last_shifts(
        ("Cruce del Carmen", "19:06", "Auquilula"), ("Cochapamba", "19:10", "Miraflores")
    )
    last = duties.DirectionShifts(line).last_buses(_both("24", "AUQUILULA", "MIRAFLORES"))
    assert last == [("19:10", True), ("19:06", True)]


def test_the_direction_is_known_by_the_ends_of_the_published_path():
    line = _last_shifts(
        ("Totoracocha", "19:07", "Eloy Alfaro"), ("Eloy Alfaro", "19:22", "Totoracocha")
    )
    routes = _both("2", "PARQUE ALTIPLANO", "MISICATA ALTO")
    middle = [f"PARADA {n}" for n in range(8)]
    # The return path names neither end: it gets the shift that is left.
    paths = {"ida": ["COMPLEJO DEPORTIVO TOTORACOCHA", *middle, "CDLA.ELOY ALFARO"],
             "retorno": ["TERMINAL", *middle, "GUAPONDELIG"]}  # fmt: skip
    last = duties.DirectionShifts(line, paths).last_buses(routes)
    assert last == [("19:07", True), ("19:22", True)]
    # A stop in the middle of the path is no clue.
    paths = {"ida": [*middle, "TOTORACOCHA", *middle]}
    last = duties.DirectionShifts(line, paths).last_buses(routes)
    assert last == [("19:22", False), ("19:22", False)]
    # Nor is one that both shifts match.
    paths = {"ida": ["TOTORACOCHA", "ELOY ALFARO"]}
    last = duties.DirectionShifts(line, paths).last_buses(routes)
    assert last == [("19:22", False), ("19:22", False)]


def test_a_terminal_with_another_name_in_the_table():
    _, (four,) = duties.read_table(_table(L4))
    last = duties.DirectionShifts(four).last_buses(ROUTES[-2:])
    assert last == [("19:09", True), ("19:47", True)]


def test_fetch_stores_the_table_and_the_last_bus_of_each_direction():
    page = b'<a href="/images/Comunicados/T.pdf" class="btn"> HORARIOS </a>'
    files = {
        duties.NEWS: page,
        "https://sircuenca.com/images/Comunicados/T.pdf": _table(L7, NULTI, L4),
        duties.PUBLISHED_ROUTES: json.dumps({"rutas": ROUTES}).encode(),
        duties.PUBLISHED_PATHS: json.dumps({"recorridos": []}).encode(),
    }
    result = duties.BusDutiesSource(files.__getitem__).fetch()
    data = result.files[duties.FILE]
    assert data["metadata"]["fecha"] == "2025-10-01"
    assert data["metadata"]["pdf"].endswith("/T.pdf")
    assert {x["nombre"]: x["linea_municipio"] for x in data["lineas"]} == {
        "7": "7", "Nulti": "34", "4": "4",
    }  # fmt: skip
    by_direction = {(r["linea"], r["sentido"]): r for r in data["rutas"]}
    assert by_direction[("7", "retorno")]["ultimo_bus"] == "19:08"
    assert by_direction[("34", "ida")]["ultimo_bus"] == "17:50"
    assert by_direction[("4", "ida")] == {
        "linea": "4", "sentido": "ida", "ultimo_bus": "19:09", "exacto": True,
    }  # fmt: skip
    assert result.summary == {"lineas": 3, "emparejadas": 3, "sentidos": 6, "sin_punta": 0}


def test_fails_loudly_without_button_or_lines():
    with pytest.raises(ValueError, match="HORARIOS"):
        duties.BusDutiesSource({duties.NEWS: b"<p>Noticias</p>"}.__getitem__).fetch()
    files = {
        duties.NEWS: b'<a href="/x.pdf">HORARIOS</a>',
        "https://sircuenca.com/x.pdf": _table("Comunicado sin tabla"),
    }
    with pytest.raises(ValueError, match="ninguna línea"):
        duties.BusDutiesSource(files.__getitem__).fetch()
