import urllib.error

import pymupdf
import pytest

from morlaco.fuentes import parroquiales as P


def _pdf(*paginas):
    """Un PDF con una página por lista de (x, y, texto)."""
    documento = pymupdf.open()
    for textos in paginas:
        pagina = documento.new_page()
        for x, y, texto in textos:
            pagina.insert_text((x, y), texto, fontsize=10)
    contenido = documento.tobytes()
    documento.close()
    return contenido


def _con_vinetas(ida, regreso, titulo="LÍNEA Nulti"):
    """Un PDF de paradas como los de SIR: dos columnas con viñetas."""
    textos = [(40, 60, "IDA"), (320, 60, "REGRESO")]
    for columna, x in ((ida, 40), (regreso, 320)):
        y = 90
        for parada in columna:
            for i, renglon in enumerate(parada.split("\n")):
                if i == 0:
                    textos.append((x, y, "•"))
                textos.append((x + 30 if i == 0 else x, y, renglon))
                y += 14
    textos.append((40, 780, titulo))
    return _pdf(textos)


# Un trozo real de la página (mayo de 2024), con su codificación Windows-1252.
PAGINA = """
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


def test_parsear_pagina_lee_empresas_lineas_y_pdf():
    lineas = P.parsear_pagina(PAGINA)
    assert [x["linea"] for x in lineas] == ["5", "Nulti", "Corazón", "Nero", "Gruta", "Ucubamba"]
    nulti = lineas[1]
    assert nulti["empresa"] == "Lancomtri" and nulti["unidades"] == 64
    assert nulti["ruta"] == "https://sircuenca.com/images/LNulti_compressed.pdf"
    assert nulti["paradas"] == "https://sircuenca.com/images/Paradas/LNulti.pdf"
    corazon = lineas[2]
    assert corazon["empresa"] == "Urbadiez" and corazon["unidades"] == 39
    # Las barras dobles del enlace no llegan a la URL.
    assert corazon["ruta"] == "https://sircuenca.com/images/LCORAZON.pdf"
    assert lineas[3]["ruta"] is None


def test_las_parroquiales_son_las_que_no_tienen_numero():
    assert P.es_parroquial("Nulti") and P.es_parroquial("Monay - Paccha")
    assert not P.es_parroquial("5") and not P.es_parroquial("13 Tejar")
    assert not P.es_parroquial("1B")


def test_paradas_con_vinetas_en_dos_columnas():
    pdf = _con_vinetas(
        ["CEMENTERIO MUNICIPAL", "NUNEZ DE BONILLA", "GONZALES SUAREZ Y PASEO DE LOS\nCANARIS"],
        ["CENTRO DE SALUD", "ESCUELA CAROLINA DE FEBRES CORDE-\nRO", "LA Y"],
    )
    paradas = P.leer_paradas(pdf)
    assert paradas["ida"] == [
        "Cementerio Municipal",
        "Núñez de Bonilla",
        "Gonzales Suárez y Paseo de los Cañaris",
    ]
    # Un nombre partido con guion se une sin espacio; «LA Y» es el cruce.
    assert paradas["regreso"] == ["Centro de Salud", "Escuela Carolina de Febres Cordero", "La Y"]


def test_paradas_en_tabla_con_codigo():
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
    paradas = P.leer_paradas(pdf)
    assert paradas["ida"] == ["Pan de Azúcar", "Ciudadela del Sindicato de Consejo Provincial"]
    # «9 de Octubre» empieza con número pero el código va antes.
    assert paradas["regreso"] == ["María Auxiliadora", "9 de Octubre"]


def test_paradas_sin_columna_de_regreso():
    pdf = _pdf([(31, 80, "IDA"), (307, 80, "REGRESO"), (33, 110, "•"), (69, 110, "TERMINAL")])
    assert P.leer_paradas(pdf) == {"ida": ["Terminal"], "regreso": []}


def _hoja_de_ruta(titulo, recorrido, horario=""):
    textos = [(40, 40, "HORARIO"), (40, 60, "CEMENTERIO"), (40, 700, f"LÍNEA {titulo}")]
    y = 715
    for renglon in recorrido:
        textos.append((40, y, renglon))
        y += 15
    for renglon in horario.split("\n") if horario else []:
        textos.append((40, y, renglon))
        y += 15
    return textos


def test_ruta_con_recorrido_y_horario():
    pdf = _pdf(
        _hoja_de_ruta(
            "LA RAYA",
            ["LA RAYA - CHOLA", "CUENCANA"],
            "Lunes a Viernes\n7:15 a 19:05\nSábados\n6:15 a 14:30",
        ),
        _hoja_de_ruta("LA RAYA", ["CHOLA CUENCANA", "- LA RAYA"], "Domingos\n7:05 a 13:45"),
    )
    sentidos = P.leer_ruta(pdf, "La Raya")
    assert sentidos == [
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


def test_ruta_descarta_la_pagina_de_otra_linea_y_lo_que_no_se_lee():
    pdf = _pdf(
        _hoja_de_ruta("CORPANCHE", ["CHECA - CORPANCHE", "IDA Y VUELTA"]),
        _hoja_de_ruta("12", ["BAÑOS - QUINTA", "CHICA"], "Lunes a Viernes\n05:40 a 22:05"),
        _hoja_de_ruta("GUALALCAY", ["GUALALCAY - FERIA LIBRE", "B50000"]),
    )
    assert P.leer_ruta(pdf, "Corpanche") == [{"recorrido": "Checa – Corpanche", "horarios": {}}]
    # Un segundo renglón con números no es parte del recorrido.
    assert P.leer_ruta(pdf, "Gualalcay") == [
        {"recorrido": "Gualalcay – Feria Libre", "horarios": {}}
    ]
    # Una hoja con solo el mapa y el lema no da nada.
    assert (
        P.leer_ruta(_pdf(_hoja_de_ruta("TURI", ["“TRABAJAMOS PARA MEJORAR DÍA A DÍA”"])), "Turi")
        == []
    )


def test_reconoce_el_titulo_aunque_venga_distinto():
    assert P.es_esta_linea("LA CÁRCEL", "Cárcel")
    assert P.es_esta_linea("BAGUANCHI DEL VALLLE", "Baguanchi del Valle")
    assert P.es_esta_linea("EL CARMEN", "Carmen")
    assert not P.es_esta_linea("12", "Corpanche")
    assert not P.es_esta_linea("CHAULLABAMBA", "Capulispamba")


def _descargador(extra=None):
    archivos = {
        P.PAGINA: PAGINA,
        "https://sircuenca.com/images/LNulti_compressed.pdf": _pdf(
            _hoja_de_ruta("NULTI", ["CEMENTERIO -", "NULTI"], "Lunes a Viernes\n06:30 a 19:40")
        ),
        "https://sircuenca.com/images/Paradas/LNulti.pdf": _con_vinetas(["CEMENTERIO"], ["NULTI"]),
        "https://sircuenca.com/images/LCORAZON.pdf": _pdf(_hoja_de_ruta("CORAZÓN", [])),
        "https://sircuenca.com/images/Paradas/LCorazon.pdf": _con_vinetas(
            ["CINCO ESQUINAS"], ["TERMINAL"], "LÍNEA Corazón"
        ),
        "https://sircuenca.com/Documents/Paradas/LINEA6.pdf": _con_vinetas(
            ["IGLESIA DEL SALADO"], ["9 DE OCTUBRE"], "LINEA 6"
        ),
        "https://sircuenca.com/images/LGRUTA.pdf": _pdf(
            _hoja_de_ruta("GRUTA", ["GRUTA - FERIA LIBRE"])
        ),
        **(extra or {}),
    }
    pedidas = []

    def descargar(url):
        pedidas.append(url)
        valor = archivos[url]
        if isinstance(valor, Exception):
            raise valor
        return valor

    return descargar, pedidas


def test_obtener_solo_parroquiales_y_sin_pdf_de_otra_linea():
    descargar, pedidas = _descargador()
    resultado = P.obtener(descargar)
    datos = resultado.archivos["buses/parroquiales.json"]
    lineas = {x["linea"]: x for x in datos["lineas"]}
    # La 5 es urbana: está en buses/rutas.json y ni se descargan sus PDF.
    assert list(lineas) == ["Corazón", "Gruta", "Nero", "Nulti", "Ucubamba"]
    assert not any("L5" in u for u in pedidas)
    nulti = lineas["Nulti"]
    assert nulti["empresa"] == "Lancomtri" and nulti["unidades_empresa"] == 64
    assert nulti["sentidos"] == [
        {
            "recorrido": "Cementerio – Nulti",
            "horarios": {"lunes_viernes": {"primer_bus": "06:30", "ultimo_bus": "19:40"}},
        }
    ]
    assert nulti["paradas"] == {"ida": ["Cementerio"], "regreso": ["Nulti"]}
    # Nero enlaza las paradas de la línea 6, y Gruta y Ucubamba el mismo PDF: no se usan.
    assert lineas["Nero"]["paradas"] == {"ida": [], "regreso": []}
    assert lineas["Nero"]["pdf_paradas"] is None
    assert lineas["Gruta"]["paradas"] == {"ida": [], "regreso": []}
    assert lineas["Gruta"]["sentidos"][0]["recorrido"] == "Gruta – Feria Libre"
    motivos = {d["linea"]: d["motivo"] for d in datos["metadata"]["pdf_descartados"]}
    assert motivos["Nero"] == "el PDF de paradas es de la línea 6"
    assert "varias líneas" in motivos["Gruta"] and "varias líneas" in motivos["Ucubamba"]
    assert "https://sircuenca.com/Documents/Paradas/LINEATURI.pdf" not in pedidas
    assert resultado.resumen == {"lineas": 5, "con_horario": 1, "con_paradas": 2}


def test_obtener_salta_un_pdf_que_ya_no_existe():
    url = "https://sircuenca.com/images/Paradas/LCorazon.pdf"
    descargar, _ = _descargador({url: urllib.error.HTTPError(url, 404, "no", None, None)})
    datos = P.obtener(descargar).archivos["buses/parroquiales.json"]
    assert datos["metadata"]["pdf_no_disponibles"] == [url]
    corazon = next(x for x in datos["lineas"] if x["linea"] == "Corazón")
    assert corazon["paradas"] == {"ida": [], "regreso": []}


def test_obtener_no_oculta_errores_del_servidor():
    url = "https://sircuenca.com/images/Paradas/LCorazon.pdf"
    descargar, _ = _descargador({url: urllib.error.HTTPError(url, 503, "caído", None, None)})
    with pytest.raises(urllib.error.HTTPError):
        P.obtener(descargar)


def test_obtener_falla_si_la_pagina_cambia_y_no_trae_lineas():
    with pytest.raises(ValueError):
        P.obtener(lambda url: b"<html>Mantenimiento</html>")
