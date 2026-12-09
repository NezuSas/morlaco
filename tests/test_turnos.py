import json

import pymupdf
import pytest

from morlaco.fuentes import turnos as T


def _tabla(*bloques, fecha="D:20251001143608-05'00'"):
    """Un PDF como el de SIR: un recuadro de texto por línea."""
    documento = pymupdf.open()
    pagina = documento.new_page(width=900, height=900)
    for i, bloque in enumerate(bloques):
        pagina.insert_text((40 + (i % 4) * 210, 60 + (i // 4) * 220), bloque, fontsize=9)
    documento.set_metadata({"creationDate": fecha})
    contenido = documento.tobytes()
    documento.close()
    return contenido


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


def _ruta(linea, sentido, origen, destino, fin="21:20"):
    dia = {"inicio": "05:40", "fin": fin, "intervalo_min": 8}
    return {"linea": linea, "sentido": sentido, "origen": origen, "destino": destino,
            "horarios": {"lunes_viernes": dia}}  # fmt: skip


RUTAS = [
    _ruta("7", "ida", "TRIGALES ALTOS", "MALL DEL RIO"),
    _ruta("7", "retorno", "MALL DEL RIO", "TRIGALES ALTOS"),
    _ruta("13", "ida", "TEJAR", "IESS"),
    _ruta("13", "retorno", "IESS", "TEJAR"),
    _ruta("13B", "ida", "MALL DEL RIO", "IESS"),
    _ruta("13B", "retorno", "IESS", "MALL DEL RIO"),
    _ruta("29", "ida", "PACCHA", "TOMAS ORDONIEZ"),
    _ruta("29", "retorno", "CEMENTERIO", "PACCHA"),
    _ruta("34", "ida", "NULTI", "CEMENTERIO"),
    _ruta("34", "retorno", "CEMENTERIO", "NULTI"),
    _ruta("11B", "ida", "SAN PEDRO", "CENTENARIO"),
    _ruta("11B", "retorno", "CENTENARIO", "SAN PEDRO"),
    _ruta("4", "ida", "PLATAFORMA DE NARANCAY", "FERIA LIBRE"),
    _ruta("4", "retorno", "FERIA LIBRE", "PLATAFORMA DE NARANCAY"),
]


def test_encuentra_el_boton_horarios():
    pagina = (
        b'<p><img src="/images/Comunicados/Comunicado10.png" /></p> '
        b'<a href="/images/Comunicados/Tablas_Octubre.pdf" class="btn btn-danger"> HORARIOS </a>'
    )
    assert T.enlace_tabla(pagina) == "https://sircuenca.com/images/Comunicados/Tablas_Octubre.pdf"
    assert T.enlace_tabla(b'<a href="/images/L5.pdf">RUTA</a>') is None


def test_lee_cada_linea_con_su_primer_y_ultimo_turno():
    fecha, lineas = T.leer_tabla(_tabla(L7, NULTI))
    assert fecha == "2025-10-01"
    assert [x["nombre"] for x in lineas] == ["7", "Nulti"]
    assert lineas[0]["primer_bus"] == [
        {"desde": "Trigales", "hora": "05:42"},
        {"desde": "Mall del Río", "hora": "05:50"},
    ]
    assert lineas[0]["ultimo_bus"] == [
        {"desde": "Trigales", "sale": "19:15", "hasta": "M. del Río", "llega": "20:15"},
        {"desde": "M. del Río", "sale": "19:08", "hasta": "Trigales", "llega": "20:13"},
    ]


def test_mismo_lugar_aunque_venga_abreviado_o_mal_escrito():
    assert T.mismo_lugar("T. Ordóñez", "TOMAS ORDONIEZ")
    assert T.mismo_lugar("Trigales", "TRIGALES ALTOS")
    assert T.mismo_lugar("M. del Río", "MALL DEL RIO")
    assert T.mismo_lugar("Balzay", "SAN JOSE DE BLAZAY")
    assert not T.mismo_lugar("Cementerio", "CENTENARIO")
    assert not T.mismo_lugar("Trigales", "")


def test_empareja_por_numero_por_puntas_y_por_nombre():
    _, lineas = T.leer_tabla(_tabla(L7, L13T, L13M, NULTI, PACCHA, SANTA_ROSA, TURI_SP, L4))
    pares = T.emparejar(lineas, RUTAS)
    assert pares["7"] == "7" and pares["4"] == "4"
    assert pares["13T"] == "13" and pares["13M"] == "13B"
    assert pares["Nulti"] == "34" and pares["Paccha"] == "29"
    assert pares["Turi SP"] == "11B"
    # Santa Rosa comparte con la 29 solo dos puntas comunes (T. Ordóñez y Cementerio):
    # la 29 ya es Paccha por su nombre, así que Santa Rosa no se empareja con nada.
    assert "Santa Rosa" not in pares


def test_el_ultimo_bus_es_el_de_la_punta_de_cada_sentido():
    _, (linea,) = T.leer_tabla(_tabla(L7))
    assert T.ultimo_por_sentido(linea, RUTAS[0]) == ("19:15", True)
    assert T.ultimo_por_sentido(linea, RUTAS[1]) == ("19:08", True)
    # Sin origen, por el destino: sale de la otra punta.
    sin_origen = _ruta("7", "ida", "", "MALL DEL RIO")
    assert T.ultimo_por_sentido(linea, sin_origen) == ("19:15", True)
    # Si ninguna punta coincide (la línea 4 del Municipio va a otras puntas), la más tarde.
    _, (cuatro,) = T.leer_tabla(_tabla(L4))
    assert T.ultimo_por_sentido(cuatro, RUTAS[12]) == ("19:47", False)


def test_obtener_guarda_la_tabla_y_el_ultimo_bus_de_cada_sentido():
    pagina = b'<a href="/images/Comunicados/T.pdf" class="btn"> HORARIOS </a>'
    archivos = {
        T.NOTICIAS: pagina,
        "https://sircuenca.com/images/Comunicados/T.pdf": _tabla(L7, NULTI, L4),
        T.RUTAS_PUBLICADAS: json.dumps({"rutas": RUTAS}).encode(),
    }
    resultado = T.obtener(archivos.__getitem__)
    datos = resultado.archivos[T.ARCHIVO]
    assert datos["metadata"]["fecha"] == "2025-10-01"
    assert datos["metadata"]["pdf"].endswith("/T.pdf")
    assert {x["nombre"]: x["linea_municipio"] for x in datos["lineas"]} == {
        "7": "7", "Nulti": "34", "4": "4",
    }  # fmt: skip
    por_sentido = {(r["linea"], r["sentido"]): r for r in datos["rutas"]}
    assert por_sentido[("7", "retorno")]["ultimo_bus"] == "19:08"
    assert por_sentido[("34", "ida")]["ultimo_bus"] == "17:50"
    assert por_sentido[("4", "ida")] == {
        "linea": "4", "sentido": "ida", "ultimo_bus": "19:47", "exacto": False,
    }  # fmt: skip
    assert resultado.resumen == {"lineas": 3, "emparejadas": 3, "sentidos": 6, "sin_punta": 2}


def test_sin_boton_o_sin_lineas_falla_en_voz_alta():
    with pytest.raises(ValueError, match="HORARIOS"):
        T.obtener({T.NOTICIAS: b"<p>Noticias</p>"}.__getitem__)
    archivos = {
        T.NOTICIAS: b'<a href="/x.pdf">HORARIOS</a>',
        "https://sircuenca.com/x.pdf": _tabla("Comunicado sin tabla"),
    }
    with pytest.raises(ValueError, match="ninguna línea"):
        T.obtener(archivos.__getitem__)
