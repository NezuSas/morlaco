"""Líneas de bus a las parroquias, según la página del Consorcio SIR (Movilízate).

El Municipio publica abiertas solo las líneas urbanas (1 a 34, 50, 100…). Las que van
a las parroquias (Nulti, Llacao, Sidcay, Turi, Baños, Tarqui…) están en la página
«Empresas de Transporte» de sircuenca.com: cada línea tiene un PDF de ruta (un mapa y,
a veces, el horario) y uno de paradas (la lista, de ida y de regreso).

Se guarda lo que los PDF dicen como texto, sin adivinar nada:

- el horario del primer y del último bus, solo si el PDF de ruta lo trae (la mayoría
  trae el mapa y un lema, sin horario);
- las paradas en orden, por su nombre: los PDF no dicen dónde queda cada una, así que
  no van al mapa;
- el enlace a cada PDF, para quien quiera ver el mapa.

La página enlaza a veces el PDF de otra línea (las paradas de «Nero» son las de la
línea 6, y Gruta, Capulispamba y Ucubamba enlazan el mismo PDF de Turi). Por eso un PDF
de paradas que comparten varias líneas, o cuyo título es el de una línea urbana, se
descarta; y de un PDF de ruta solo se usan las páginas cuyo título es esta línea.
"""

from __future__ import annotations

import difflib
import html
import re
import urllib.error
from typing import Any

import pymupdf

from morlaco import red
from morlaco.comun import Resultado, decodificar, hora, limpiar, nombre_propio, sin_tildes

# Sin esto, pymupdf imprime una sugerencia de instalar otro paquete en cada ejecución.
if hasattr(pymupdf, "no_recommend_layout"):
    pymupdf.no_recommend_layout()

BASE = "https://sircuenca.com"
PAGINA = f"{BASE}/index.php/es/features/empresas-de-transporte"
ARCHIVO = "buses/parroquiales.json"

_FICHA = re.compile(
    r"<h2[^>]*>(?P<empresa>.*?)</h2>"
    r"|>\s*(?P<unidades>\d+)\s*(?:</\w+>\s*)*(?:&nbsp;|\xa0|\s)*Unidades"
    r"|>\s*LINEA\s*(?P<linea>[^<]+)<"
    r'|<a href="(?P<pdf>[^"]+\.pdf)"[^>]*>(?P<boton>.*?)</a>',
    re.S | re.I,
)
_ETIQUETA = re.compile(r"<[^>]+>")
_DIAS = {
    "lunes a viernes": "lunes_viernes",
    "sabado": "sabados",
    "sabados": "sabados",
    "domingo": "domingos",
    "domingos": "domingos",
}
_HORARIO = re.compile(
    r"(lunes a viernes|s[aá]bados?|domingos?)\s*\n\s*(\d{1,2}:\d{2})\s*a\s*(\d{1,2}:\d{2})",
    re.I,
)
_RECORRIDO = re.compile(r"^([A-ZÑ. ]+?) - ([A-ZÑ. ]+?)(?: IDA Y VUELTA)?$")
_ENCABEZADOS = {"IDA", "REGRESO", "RETORNO", "VUELTA"}
_CODIGO = re.compile(r"^\d{2,4}\s+(?=\S)")


def _texto(fragmento: str) -> str:
    return limpiar(html.unescape(_ETIQUETA.sub(" ", fragmento)))


def parsear_pagina(contenido: bytes) -> list[dict[str, Any]]:
    """Las líneas de la página, en orden: empresa, unidades, nombre y sus dos PDF."""
    texto = decodificar(contenido)
    lineas: list[dict[str, Any]] = []
    empresa: str | None = None
    unidades: int | None = None
    actual: dict[str, Any] | None = None
    for m in _FICHA.finditer(texto):
        if m.group("empresa") is not None:
            empresa, unidades, actual = _texto(m.group("empresa")) or None, None, None
        elif m.group("unidades"):
            unidades = int(m.group("unidades"))
        elif m.group("linea"):
            actual = {
                "empresa": empresa,
                "unidades": unidades,
                "linea": _texto(m.group("linea")),
                "ruta": None,
                "paradas": None,
            }
            lineas.append(actual)
        elif m.group("pdf") and actual is not None:
            clave = "paradas" if "PARADAS" in _texto(m.group("boton")).upper() else "ruta"
            if actual[clave] is None:
                actual[clave] = _absoluta(m.group("pdf"))
    return lineas


def _absoluta(enlace: str) -> str:
    if enlace.startswith("http"):
        return enlace
    return BASE + "/" + re.sub(r"/+", "/", enlace).lstrip("/")


def es_parroquial(nombre: str) -> bool:
    """Las urbanas tienen número (5, 13 Tejar, 1B); las parroquiales, solo nombre."""
    return not re.search(r"\d", nombre)


def _normal(texto: str) -> str:
    return " ".join(re.sub(r"[^A-Z0-9 ]", " ", sin_tildes(texto).upper()).split())


def es_esta_linea(titulo: str, linea: str) -> bool:
    """¿El título de la página del PDF («LA CÁRCEL», «BAGUANCHI DEL VALLLE») es esta línea?"""
    t, n = _normal(titulo), _normal(linea)
    if not t or not n:
        return False
    if n in t.split(" - ")[0] or t in n:
        return True
    return difflib.SequenceMatcher(None, t, n).ratio() >= 0.85


def _es_vineta(texto: str) -> bool:
    return len(texto) == 1 and not texto.isalnum()


def leer_paradas(contenido: bytes) -> dict[str, list[str]]:
    """Las paradas de ida y de regreso de un PDF de paradas, en orden.

    Hay dos formatos: una lista con viñetas en dos columnas, y una tabla en la que cada
    parada lleva delante su código ("496 PAN DE AZUCAR"). Una línea sin viñeta ni código
    es la continuación de la parada anterior (un nombre largo partido en dos).
    """
    documento = pymupdf.open(stream=contenido, filetype="pdf")
    columnas: dict[str, list[str]] = {"ida": [], "regreso": []}
    try:
        for pagina in documento:
            _leer_pagina_de_paradas(pagina, columnas)
    finally:
        documento.close()
    return {k: [n for p in v if (n := nombre_parada(p))] for k, v in columnas.items()}


def nombre_parada(texto: str) -> str:
    """«LA Y» -> «La Y» (el cruce, no la conjunción); sin corchetes ni comas sueltos."""
    nombre = nombre_propio(re.sub(r"[\]\[;,:]+$", "", texto.strip()))
    return re.sub(r"\b([Ll]a) y(?=\d*\b)", r"\1 Y", nombre)


def _leer_pagina_de_paradas(pagina: Any, columnas: dict[str, list[str]]) -> None:
    trozos = []
    for bloque in pagina.get_text("dict")["blocks"]:
        for renglon in bloque.get("lines", []):
            for tramo in renglon["spans"]:
                texto = limpiar(tramo["text"])
                if texto:
                    trozos.append((tramo["bbox"], texto))
    encabezados = {t.upper(): b for b, t in trozos if t.upper() in _ENCABEZADOS}
    if "IDA" not in encabezados:
        return
    arriba = max(b[3] for b in encabezados.values())
    cuerpo = [(b, t) for b, t in trozos if b[1] >= arriba - 1 and t.upper() not in _ENCABEZADOS]
    cuerpo = [(b, t) for b, t in cuerpo if not re.match(r"L[ÍI]NEA\b", t.upper())]
    if not cuerpo:
        return
    corte = _corte_de_columnas([b[0] for b, _ in cuerpo], encabezados)
    con_codigo = sum(bool(_CODIGO.match(t)) for _, t in cuerpo) > len(cuerpo) / 2
    vinetas = [b for b, t in cuerpo if _es_vineta(t)]

    def con_vineta(b: tuple[float, ...], columna: str) -> bool:
        medio = (b[1] + b[3]) / 2
        return any(
            abs((v[1] + v[3]) / 2 - medio) < 4 and (v[0] >= corte) == (columna == "regreso")
            for v in vinetas
        )

    for b, texto in sorted(cuerpo, key=lambda x: (x[0][0] >= corte, x[0][1], x[0][0])):
        if _es_vineta(texto):
            continue
        columna = "regreso" if b[0] >= corte else "ida"
        lista = columnas[columna]
        texto = texto.lstrip("•· ").strip()
        if con_codigo:
            nueva = bool(_CODIGO.match(texto))
            texto = _CODIGO.sub("", texto)
        else:
            nueva = con_vineta(b, columna)
        if not texto:
            continue
        if nueva or not lista:
            lista.append(texto)
        elif lista[-1].endswith("-"):
            lista[-1] = lista[-1][:-1] + texto
        else:
            lista[-1] += " " + texto


def _corte_de_columnas(xs: list[float], encabezados: dict[str, Any]) -> float:
    """La x que separa la columna de ida de la de regreso: el hueco más ancho entre los
    bordes izquierdos del texto. Sin encabezado de regreso, todo es de ida."""
    regreso = next(
        (encabezados[k] for k in ("REGRESO", "RETORNO", "VUELTA") if k in encabezados), None
    )
    if regreso is None:
        return float("inf")
    bordes = sorted(set(round(x) for x in xs))
    huecos = [(b - a, (a + b) / 2) for a, b in zip(bordes, bordes[1:], strict=False)]
    ancho, medio = max(huecos, default=(0, regreso[0] - 10))
    return medio if ancho > 40 else regreso[0] - 10


def leer_ruta(contenido: bytes, linea: str) -> list[dict[str, Any]]:
    """Los sentidos que trae un PDF de ruta: su recorrido y el horario, si lo dice.

    Cada página es un sentido. Solo se usan las páginas cuyo título es esta línea (hay
    PDF con una página de otra línea) y que traen recorrido u horario.
    """
    documento = pymupdf.open(stream=contenido, filetype="pdf")
    sentidos = []
    try:
        for pagina in documento:
            sentido = _leer_pagina_de_ruta(pagina.get_text(), linea)
            if sentido:
                sentidos.append(sentido)
    finally:
        documento.close()
    return sentidos


def _leer_pagina_de_ruta(texto: str, linea: str) -> dict[str, Any] | None:
    renglones = [limpiar(r) for r in texto.splitlines()]
    renglones = [r for r in renglones if r]
    for i, r in enumerate(renglones):
        m = re.match(r"^L[ÍI]NEA\b\s*(.*)$", r, re.I)
        if not m:
            continue
        resto = renglones[i + 1 :]
        titulo = m.group(1) or (resto.pop(0) if resto else "")
        if not es_esta_linea(titulo, linea):
            return None
        recorrido = _recorrido(resto)
        horarios = _horarios(texto)
        if not recorrido and not horarios:
            return None
        return {"recorrido": recorrido, "horarios": horarios}
    return None


def _recorrido(renglones: list[str]) -> str | None:
    """«LA RAYA - CHOLA» + «CUENCANA» -> «La Raya – Chola Cuencana». Solo si se lee claro.

    El recorrido ocupa uno o dos renglones bajo el título; se queda el más largo que sea
    «origen - destino» con solo letras (un segundo renglón con números no es parte de él).
    """
    mejor = None
    junto = ""
    for r in renglones[:2]:
        if re.match(r"(?i)^(lunes|s[aá]bado|domingo|horario|.?trabajamos)", r):
            break
        junto = limpiar(f"{junto} {r}")
        if junto.count(" - ") == 1 and _RECORRIDO.match(sin_tildes(junto).upper()):
            origen, destino = (limpiar(p) for p in junto.split(" - "))
            destino = re.sub(r"(?i)\s+IDA Y VUELTA$", "", destino)
            mejor = f"{nombre_propio(origen)} – {nombre_propio(destino)}"
    return mejor


def _horarios(texto: str) -> dict[str, dict[str, str]]:
    horarios: dict[str, dict[str, str]] = {}
    for dia, inicio, fin in _HORARIO.findall(texto):
        clave = _DIAS.get(sin_tildes(dia).lower())
        if clave and clave not in horarios:
            horarios[clave] = {"primer_bus": hora(inicio) or inicio, "ultimo_bus": hora(fin) or fin}
    return horarios


def _bajar(descargar: red.Descargador, url: str, faltan: list[str]) -> bytes | None:
    """El PDF, o None si la página lo enlaza pero ya no existe (un error 4xx)."""
    try:
        return descargar(url)
    except urllib.error.HTTPError as error:
        if error.code >= 500:
            raise
        faltan.append(url)
        return None


def obtener(descargar: red.Descargador = red.descargar) -> Resultado:
    todas = parsear_pagina(descargar(PAGINA))
    if not todas:
        raise ValueError("la página de empresas de transporte no trae ninguna línea")
    usos: dict[str, int] = {}
    for f in todas:
        if f["paradas"]:
            usos[f["paradas"]] = usos.get(f["paradas"], 0) + 1
    faltan: list[str] = []
    descartados: list[dict[str, str]] = []
    lineas = []
    for ficha in todas:
        if not es_parroquial(ficha["linea"]):
            continue
        sentidos: list[dict[str, Any]] = []
        if ficha["ruta"] and (pdf := _bajar(descargar, ficha["ruta"], faltan)):
            sentidos = leer_ruta(pdf, ficha["linea"])
        paradas: dict[str, list[str]] = {"ida": [], "regreso": []}
        url_paradas = ficha["paradas"]
        if url_paradas and usos[url_paradas] > 1:
            motivo = "el mismo PDF de paradas está enlazado en varias líneas"
            descartados.append({"linea": ficha["linea"], "pdf": url_paradas, "motivo": motivo})
            url_paradas = None
        elif url_paradas and (pdf := _bajar(descargar, url_paradas, faltan)):
            titulo = _titulo_de_paradas(pdf)
            if titulo and re.search(r"\d", titulo):
                motivo = f"el PDF de paradas es de la línea {titulo}"
                descartados.append({"linea": ficha["linea"], "pdf": url_paradas, "motivo": motivo})
                url_paradas = None
            else:
                paradas = leer_paradas(pdf)
        lineas.append(
            {
                "linea": nombre_propio(ficha["linea"]),
                "empresa": nombre_propio(ficha["empresa"] or ""),
                "unidades_empresa": ficha["unidades"],
                "sentidos": sentidos,
                "paradas": paradas,
                "pdf_ruta": ficha["ruta"],
                "pdf_paradas": url_paradas,
            }
        )
    lineas.sort(key=lambda x: (sin_tildes(x["linea"]).lower(), x["empresa"]))
    datos = {
        "metadata": {
            "titulo": "Líneas de bus a las parroquias",
            "fuente": "Consorcio SIR Cuenca (Movilízate) y Cámara de Transporte de Cuenca",
            "pagina": PAGINA,
            "nota": "Lo que dicen como texto los PDF de cada línea, publicados entre agosto y "
            "octubre de 2024. El horario es el del primer y el último bus y solo está si el "
            "PDF lo trae. Las paradas van en orden y por su nombre: los PDF no dicen dónde "
            "queda cada una. Las líneas urbanas están en buses/rutas.json (Municipio).",
            "pdf_descartados": descartados,
            "pdf_no_disponibles": faltan,
        },
        "lineas": lineas,
    }
    return Resultado(
        archivos={ARCHIVO: datos},
        resumen={
            "lineas": len(lineas),
            "con_horario": sum(any(s["horarios"] for s in x["sentidos"]) for x in lineas),
            "con_paradas": sum(
                bool(x["paradas"]["ida"] or x["paradas"]["regreso"]) for x in lineas
            ),
        },
    )


def _titulo_de_paradas(contenido: bytes) -> str | None:
    """El «LÍNEA X» del PDF de paradas («LINEA 6», «LÍNEA Nulti»)."""
    documento = pymupdf.open(stream=contenido, filetype="pdf")
    try:
        texto = "\n".join(p.get_text() for p in documento)
    finally:
        documento.close()
    m = re.search(r"L[ÍI]NEA\s+([^\n]+)", texto, re.I)
    return limpiar(m.group(1)) if m else None
