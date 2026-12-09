"""Primer y último bus de cada línea, según la tabla del Consorcio SIR y la Cámara de Transporte.

El 1 de octubre de 2025 el Consorcio SIR Cuenca y la Cámara de Transporte publicaron un
comunicado: el servicio de noche termina hacia las 20:00. Con él, un botón «HORARIOS»
enlaza un PDF con el primer turno y el último turno de cada línea (de qué punta sale y a
qué hora, y a qué hora termina). Los horarios abiertos del Municipio (rutas.json) son de
marzo de 2025 y dicen que muchas líneas siguen hasta las 21:00 o las 22:00.

Esta fuente lee la tabla tal como viene y la empareja con las líneas del Municipio:

- por número («7» con «7»; «13T» con la 13 de Tejar y «13M» con la 13B de Mall del Río,
  según qué puntas comparten);
- las de parroquia, por su nombre en las puntas del Municipio («Nulti» con la 34) o
  por compartir las dos puntas («Turi SP», San Pedro – Centenario, con la 11B).

Para cada sentido del Municipio guarda la hora del último bus que sale de su punta. Si
no se reconoce la punta, guarda la más tarde de las dos y lo marca (exacto: false). La
app y la web nunca alargan un horario con esto: solo lo recortan.
"""

from __future__ import annotations

import difflib
import html
import json
import re
from typing import Any

import pymupdf

from morlaco import red
from morlaco.comun import Resultado, decodificar, hora, limpiar, sin_tildes

if hasattr(pymupdf, "no_recommend_layout"):
    pymupdf.no_recommend_layout()

BASE = "https://sircuenca.com"
NOTICIAS = f"{BASE}/index.php/es/j-stuff/18-noticias"
RUTAS_PUBLICADAS = "https://nezusas.github.io/morlaco/datos/buses/rutas.json"
ARCHIVO = "buses/turnos.json"

_BOTON = re.compile(r'<a\s[^>]*href="(?P<pdf>[^"]+\.pdf)"[^>]*>\s*HORARIOS?\s*</a>', re.I)
_HORA_AL_FINAL = re.compile(r"^(?P<lugar>.*?)[:\s]+(?P<hora>\d{1,2}:\d{2})\s*$")
_VACIAS = {"DE", "DEL", "LA", "EL", "LOS", "LAS", "Y", "C", "M", "T", "P", "CC", "SAN", "STA"}


def enlace_tabla(pagina: bytes) -> str | None:
    """La dirección del PDF del botón «HORARIOS» de la página de noticias."""
    encontrado = _BOTON.search(decodificar(pagina))
    if not encontrado:
        return None
    ruta = html.unescape(encontrado["pdf"])
    return ruta if ruta.startswith("http") else BASE + "/" + ruta.lstrip("/")


def _fecha(documento: pymupdf.Document) -> str | None:
    creado = re.match(r"D:(\d{4})(\d{2})(\d{2})", documento.metadata.get("creationDate") or "")
    return "-".join(creado.groups()) if creado else None


def leer_tabla(contenido: bytes) -> tuple[str | None, list[dict[str, Any]]]:
    """La fecha del PDF y, por línea, su primer turno y su último turno."""
    with pymupdf.open(stream=contenido, filetype="pdf") as documento:
        texto = "\n".join(pagina.get_text() for pagina in documento)
        fecha = _fecha(documento)
    lineas = []
    for bloque in re.split(r"^\s*L[íi]nea\s+", texto, flags=re.M)[1:]:
        renglones = [limpiar(r) for r in bloque.splitlines() if limpiar(r)]
        nombre, parte = renglones[0], None
        primer: list[dict[str, str]] = []
        ultimo: list[dict[str, str]] = []
        for renglon in renglones[1:]:
            if re.match(r"1\s*°?\s*Turno", renglon, re.I):
                parte = "primer"
                continue
            if re.match(r"[ÚU]ltimo\s+Turno", renglon, re.I):
                parte = "ultimo"
                continue
            par = _HORA_AL_FINAL.match(renglon)
            if not par or not par["lugar"].strip(" :"):
                continue
            lugar, cuando = par["lugar"].strip(" :"), hora(par["hora"])
            if parte == "primer":
                primer.append({"desde": lugar, "hora": cuando})
            elif parte == "ultimo" and re.match(r"Inicio\s", lugar, re.I):
                ultimo.append({"desde": re.sub(r"^Inicio\s+", "", lugar, flags=re.I),
                               "sale": cuando})  # fmt: skip
            elif parte == "ultimo" and re.match(r"Finalizaci[óo]n\s", lugar, re.I) and ultimo:
                ultimo[-1]["hasta"] = re.sub(r"^Finalizaci[óo]n\s+", "", lugar, flags=re.I)
                ultimo[-1]["llega"] = cuando
        if primer or ultimo:
            lineas.append({"nombre": nombre, "primer_bus": primer, "ultimo_bus": ultimo})
    return fecha, lineas


def _palabras(lugar: str | None) -> list[str]:
    limpio = re.sub(r"[^A-Z0-9 ]", " ", sin_tildes(lugar or "").upper())
    return [p for p in limpio.split() if p not in _VACIAS and len(p) > 1]


def mismo_lugar(a: str | None, b: str | None) -> bool:
    """«T. Ordóñez» es «TOMAS ORDONIEZ»; «Trigales» es «TRIGALES ALTOS»."""
    pa, pb = _palabras(a), _palabras(b)
    if not pa or not pb:
        return False
    corto, largo = sorted((pa, pb), key=len)
    return all(
        any(difflib.SequenceMatcher(None, x, y).ratio() >= 0.82 for y in largo) for x in corto
    )


def _puntas_tabla(linea: dict[str, Any]) -> list[str]:
    return [p["desde"] for p in linea["primer_bus"]] + [u["desde"] for u in linea["ultimo_bus"]]


def _comunes(linea: dict[str, Any], puntas: list[str]) -> int:
    propias = _puntas_tabla(linea)
    return sum(any(mismo_lugar(p, q) for q in propias) for p in puntas if p)


def emparejar(lineas: list[dict[str, Any]], rutas: list[dict[str, Any]]) -> dict[str, str]:
    """De cada nombre de la tabla, la línea del Municipio que es (si se reconoce)."""
    puntas: dict[str, list[str]] = {}
    for ruta in rutas:
        lista = puntas.setdefault(str(ruta["linea"]), [])
        for punta in (ruta.get("origen"), ruta.get("destino")):
            if punta and punta not in lista:
                lista.append(punta)
    # Cuánto se confía en cada forma de emparejar. Si dos nombres de la tabla caen en la
    # misma línea del Municipio, se queda el más seguro; si empatan, ninguno.
    elegidas: dict[str, list[tuple[int, str]]] = {}
    for linea in lineas:
        nombre = linea["nombre"]
        numero = re.fullmatch(r"(\d+)\s*([A-Za-z]?)", nombre)
        if numero and not numero[2] and numero[1] in puntas:
            candidatas, minimo, confianza = [numero[1]], 0, 4
        elif numero:
            candidatas = [x for x in puntas if re.fullmatch(numero[1] + r"[A-Z]?", x)]
            minimo, confianza = 1, 2
        else:
            clave = r"\b" + re.escape(sin_tildes(nombre).upper()) + r"\b"
            por_nombre = [
                x for x, ps in puntas.items() if any(re.search(clave, sin_tildes(p)) for p in ps)
            ]
            if len(por_nombre) == 1:
                candidatas, minimo, confianza = por_nombre, 0, 3
            else:
                candidatas, minimo, confianza = list(puntas), 2, 1
        puntaje = sorted(((_comunes(linea, puntas[x]), x) for x in candidatas), reverse=True)
        if not puntaje or puntaje[0][0] < minimo:
            continue
        if len(puntaje) > 1 and puntaje[1][0] == puntaje[0][0] and minimo:
            continue  # dos líneas igual de parecidas: no se adivina
        elegidas.setdefault(puntaje[0][1], []).append((confianza, nombre))
    pares: dict[str, str] = {}
    for municipio, opciones in elegidas.items():
        opciones.sort(reverse=True)
        if len(opciones) == 1 or opciones[0][0] > opciones[1][0]:
            pares[opciones[0][1]] = municipio
    return pares


def ultimo_por_sentido(linea: dict[str, Any], ruta: dict[str, Any]) -> tuple[str | None, bool]:
    """La hora del último bus que sale de la punta de este sentido, y si se reconoció."""
    salidas = [u for u in linea["ultimo_bus"] if u.get("sale")]
    if not salidas:
        return None, False
    for salida in salidas:
        if mismo_lugar(salida["desde"], ruta.get("origen")):
            return salida["sale"], True
    otras = [s for s in salidas if not mismo_lugar(s["desde"], ruta.get("destino"))]
    if ruta.get("destino") and len(otras) == 1 < len(salidas):
        return otras[0]["sale"], True
    return max(s["sale"] for s in salidas), False


def obtener(descargar: red.Descargador = red.descargar) -> Resultado:
    pdf = enlace_tabla(descargar(NOTICIAS))
    if not pdf:
        raise ValueError("la página de noticias del Consorcio SIR ya no enlaza «HORARIOS»")
    fecha, lineas = leer_tabla(descargar(pdf))
    if not lineas:
        raise ValueError("el PDF de horarios no trae ninguna línea")
    rutas = json.loads(descargar(RUTAS_PUBLICADAS))["rutas"]
    pares = emparejar(lineas, rutas)
    por_linea = {v: k for k, v in pares.items()}
    tabla = {x["nombre"]: x for x in lineas}
    sentidos = []
    for ruta in rutas:
        nombre = por_linea.get(str(ruta["linea"]))
        if not nombre:
            continue
        sale, exacto = ultimo_por_sentido(tabla[nombre], ruta)
        if sale:
            sentidos.append({"linea": str(ruta["linea"]), "sentido": ruta.get("sentido"),
                             "ultimo_bus": sale, "exacto": exacto})  # fmt: skip
    datos = {
        "metadata": {
            "titulo": "Primer y último bus de cada línea",
            "fuente": "Consorcio SIR Cuenca (Movilízate) y Cámara de Transporte de Cuenca",
            "pagina": NOTICIAS,
            "pdf": pdf,
            "fecha": fecha,
            "nota": (
                "Tabla publicada con el comunicado del 1 de octubre de 2025: el servicio de "
                "noche termina hacia las 20:00. No dice si cambia el fin de semana, así que "
                "solo se usa para recortar el último bus de los horarios del Municipio."
            ),
        },
        "lineas": [{**x, "linea_municipio": pares.get(x["nombre"])} for x in lineas],
        "rutas": sentidos,
    }
    return Resultado(
        archivos={ARCHIVO: datos},
        resumen={
            "lineas": len(lineas),
            "emparejadas": len(pares),
            "sentidos": len(sentidos),
            "sin_punta": sum(not s["exacto"] for s in sentidos),
        },
    )
