"""Rutas, recorridos y paradas de buses urbanos, del portal Cuenca en Datos.

El portal del GAD Municipal de Cuenca es un CKAN con API. Se toma el CSV más
reciente de cada conjunto de datos:

- Rutas de transporte público: línea, compañía, origen, destino, hora de inicio,
  hora de fin e intervalo entre buses, para lunes a viernes, sábados y domingos.
- Recorrido de las rutas: los puntos por los que pasa cada línea, en orden.
- Paradas de transporte público: ubicación y coordenadas. En el CSV publicado las
  coordenadas vienen con puntos de miles ("-2.895.956" en vez de "-2.895956");
  aquí se corrigen y se descartan las que caen fuera de Cuenca.

A esas paradas se suman las de la IDE del Municipio (capa `paradas_bus_total`, unas
1.300) que no tienen ya una del portal a menos de 30 m: el portal deja sin paradas
barrios enteros. La IDE no dice qué líneas paran en cada una (eso lo da la cercanía al
recorrido) y es un extra: si no responde, se conservan las ya publicadas.
"""

from __future__ import annotations

import csv
import io
import json
import math
import re
import sys
from typing import Any
from urllib.parse import urlencode

from morlaco import gtfs, red
from morlaco.comun import Resultado, decodificar, hora, limpiar, nombre_propio
from morlaco.fuentes import trazados

CKAN = "https://cuencaendatos.cuenca.gob.ec"
DATASETS = {
    "rutas": "f15c8808-0d12-4f97-bfd4-3b2f85ea84d1",
    "recorridos": "4c727738-890e-445c-9b20-32df271db766",
    "paradas": "d98292ca-7c70-422a-ac6f-1b43194ff5ba",
}
DIAS_SERVICIO = {
    "lunes_viernes": "LUNES_VIERNES",
    "sabados": "SABADOS",
    "domingos": "DOMINGOS",
}
PARADAS_IDE = (
    f"{trazados.IDE_WFS}?service=WFS&version=2.0.0&request=GetFeature"
    "&typeNames=dahp_movilidad:paradas_bus_total&outputFormat=application/json&srsName=EPSG:4326"
)
PARADAS_PUBLICADAS = "https://nezusas.github.io/morlaco/datos/buses/paradas.geojson"
# Las paradas de la IDE llevan su número (gid) más esto, para no chocar con las del portal.
ID_IDE = 100_000
# Una parada de la IDE a menos de esto de una del portal es la misma.
MISMA_PARADA_M = 30
# Rectángulo amplio alrededor del cantón Cuenca, para descartar coordenadas erróneas.
LATITUD = (-3.25, -2.6)
LONGITUD = (-79.45, -78.75)


def _filas(texto: str) -> list[dict[str, str]]:
    lector = csv.DictReader(io.StringIO(texto))
    return [{limpiar(k).upper(): limpiar(v) for k, v in fila.items() if k} for fila in lector]


def _orden_linea(linea: str) -> tuple[int, str]:
    numero = re.match(r"\d+", linea)
    return (int(numero.group()) if numero else 10**6, linea)


def intervalo_minutos(texto: str) -> int | None:
    """'0:09' -> 9, '1:00' -> 60, '' -> None."""
    texto = texto.strip()
    if not texto:
        return None
    try:
        if ":" not in texto:
            return int(texto)
        horas, minutos = texto.split(":")[:2]
        return int(horas) * 60 + int(minutos)
    except ValueError:
        return None


def parsear_rutas(texto: str) -> list[dict[str, Any]]:
    rutas = []
    for fila in _filas(texto):
        if not fila.get("LINEA"):
            continue
        horarios: dict[str, Any] = {}
        for clave, prefijo in DIAS_SERVICIO.items():
            inicio = hora(fila.get(f"{prefijo}_INICIO"))
            fin = hora(fila.get(f"{prefijo}_FIN"))
            intervalo = intervalo_minutos(fila.get(f"{prefijo}_INTERVALO", ""))
            sin_servicio = inicio is None and fin is None and intervalo is None
            horarios[clave] = (
                None if sin_servicio else {"inicio": inicio, "fin": fin, "intervalo_min": intervalo}
            )
        rutas.append(
            {
                "linea": fila["LINEA"],
                "compania": fila.get("COMPANIA", ""),
                "sentido": fila.get("SENTIDO", "").lower(),
                "origen": fila.get("ORIGEN", ""),
                "destino": fila.get("DESTINO", ""),
                "horarios": horarios,
            }
        )
    rutas.sort(key=lambda r: (_orden_linea(r["linea"]), r["sentido"]))
    return rutas


_PUNTO_PEGADO = re.compile(r"(?<=[A-Za-z])\.(?=[A-Za-z])")


def parsear_recorridos(texto: str) -> list[dict[str, Any]]:
    """Agrupa los puntos de recorrido por línea y sentido, conservando el orden.

    "sentidos" guarda los puntos tal como los publica el municipio (en mayúsculas y sin
    tildes) y "pasa_por", los mismos con el nombre pulido para mostrarlos.
    """
    lineas: dict[str, dict[str, list[str]]] = {}
    for fila in _filas(texto):
        linea, punto = fila.get("LINEA"), fila.get("PUNTO_RECORRIDO")
        if not linea or not punto:
            continue
        sentido = fila.get("SENTIDO", "").lower() or "sin_sentido"
        lineas.setdefault(linea, {}).setdefault(sentido, []).append(punto)
    return [
        {
            "linea": linea,
            "sentidos": lineas[linea],
            # "CDLA.ELOY ALFARO" -> "Ciudadela Eloy Alfaro": se separa la abreviatura pegada.
            "pasa_por": {
                s: [nombre_propio(_PUNTO_PEGADO.sub(". ", p)) for p in puntos]
                for s, puntos in lineas[linea].items()
            },
        }
        for linea in sorted(lineas, key=_orden_linea)
    ]


def corregir_coordenada(texto: str, digitos_enteros: int) -> float:
    """Recupera una coordenada con puntos de miles: '-2.895.956' -> -2.895956.

    Se quitan todos los separadores y se pone el punto decimal después de los
    dígitos enteros esperados (1 para la latitud de Cuenca, 2 para la longitud).
    """
    limpio = texto.strip()
    digitos = re.sub(r"\D", "", limpio)
    if len(digitos) <= digitos_enteros:
        raise ValueError(f"Coordenada sin decimales: {texto!r}")
    valor = float(f"{digitos[:digitos_enteros]}.{digitos[digitos_enteros:]}")
    return -valor if limpio.startswith("-") else valor


def parsear_paradas(texto: str) -> tuple[dict[str, Any], int]:
    """Devuelve las paradas como FeatureCollection y cuántas se descartaron."""
    entidades = []
    descartadas = 0
    for fila in _filas(texto):
        try:
            latitud = corregir_coordenada(fila.get("LATITUD", ""), 1)
            longitud = corregir_coordenada(fila.get("LONGITUD", ""), 2)
        except ValueError:
            descartadas += 1
            continue
        if not (LATITUD[0] <= latitud <= LATITUD[1] and LONGITUD[0] <= longitud <= LONGITUD[1]):
            descartadas += 1
            continue
        identificador = fila.get("N", "")
        entidades.append(
            {
                "type": "Feature",
                "properties": {
                    "id": int(identificador) if identificador.isdigit() else identificador,
                    "ubicacion": fila.get("UBICACION", ""),
                    "nombre": gtfs.nombre_parada(fila.get("UBICACION", "")),
                    "tiene_paleta": fila.get("PALETA", "").upper() == "SI",
                    "fuente": "portal",
                },
                "geometry": {"type": "Point", "coordinates": [longitud, latitud]},
            }
        )
    return {"type": "FeatureCollection", "features": entidades}, descartadas


def parsear_paradas_ide(contenido: bytes) -> list[dict[str, Any]]:
    """Las paradas de la capa `paradas_bus_total` de la IDE, con el mismo formato que las
    del portal y `fuente: "ide"`. Las que no tienen punto o caen fuera de Cuenca se omiten."""
    datos = json.loads(contenido)
    if not isinstance(datos, dict) or not isinstance(datos.get("features"), list):
        raise ValueError("la IDE no devolvió paradas")
    paradas = []
    for f in datos["features"]:
        propiedades = f.get("properties") or {}
        geometria = f.get("geometry") or {}
        puntos = geometria.get("coordinates") or []
        if geometria.get("type") == "Point":
            puntos = [puntos]
        gid = propiedades.get("gid")
        if not puntos or len(puntos[0]) < 2 or not isinstance(gid, int):
            continue
        longitud, latitud = (round(float(x), 7) for x in puntos[0][:2])
        if not (LATITUD[0] <= latitud <= LATITUD[1] and LONGITUD[0] <= longitud <= LONGITUD[1]):
            continue
        ubicacion = limpiar(propiedades.get("descripcio") or "")
        paradas.append(
            {
                "type": "Feature",
                "properties": {
                    "id": ID_IDE + gid,
                    "ubicacion": ubicacion,
                    "nombre": gtfs.nombre_parada(ubicacion),
                    "fuente": "ide",
                },
                "geometry": {"type": "Point", "coordinates": [longitud, latitud]},
            }
        )
    return paradas


def _metros(a: list[float], b: list[float]) -> float:
    dx = (a[0] - b[0]) * 111_320 * math.cos(math.radians(a[1]))
    dy = (a[1] - b[1]) * 110_574
    return math.hypot(dx, dy)


def sumar_paradas_ide(
    portal: list[dict[str, Any]], ide: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], int]:
    """Las del portal más las de la IDE que no tienen una del portal a menos de
    MISMA_PARADA_M; y cuántas de la IDE se dejaron por repetidas."""
    celda = 0.001  # unos 110 m
    rejilla: dict[tuple[int, int], list[list[float]]] = {}
    for p in portal:
        punto = p["geometry"]["coordinates"]
        clave = (int(punto[0] // celda), int(punto[1] // celda))
        rejilla.setdefault(clave, []).append(punto)
    sumadas = []
    repetidas = 0
    for p in ide:
        punto = p["geometry"]["coordinates"]
        cx, cy = int(punto[0] // celda), int(punto[1] // celda)
        cerca = (
            q
            for x in (cx - 1, cx, cx + 1)
            for y in (cy - 1, cy, cy + 1)
            for q in rejilla.get((x, y), [])
        )
        if any(_metros(punto, q) < MISMA_PARADA_M for q in cerca):
            repetidas += 1
        else:
            sumadas.append(p)
    return portal + sumadas, repetidas


def _paradas_ide(descargar: red.Descargador) -> list[dict[str, Any]] | None:
    """Las paradas de la IDE, o None si no responde: entonces se usan las de la IDE ya
    publicadas (o ninguna, si tampoco se pueden bajar). Un error en los datos sí se lanza."""
    try:
        if descargar is red.descargar:
            return parsear_paradas_ide(red.descargar(PARADAS_IDE, timeout=60, intentos=2))
        return parsear_paradas_ide(descargar(PARADAS_IDE))
    except Exception as error:
        if not red.es_error_de_red(error):
            raise
        print(
            f"[aviso] buses: la IDE no responde ({error}); quedan sus paradas ya publicadas",
            file=sys.stderr,
        )
        return None


def _paradas_ide_publicadas(descargar: red.Descargador) -> list[dict[str, Any]]:
    try:
        publicadas = json.loads(descargar(PARADAS_PUBLICADAS))
        return [f for f in publicadas["features"] if f["properties"].get("fuente") == "ide"]
    except Exception:
        return []


def csv_mas_reciente(paquete: dict[str, Any]) -> dict[str, Any]:
    """El recurso CSV más reciente de un conjunto de datos de CKAN."""
    csvs = [r for r in paquete.get("resources", []) if (r.get("format") or "").upper() == "CSV"]
    if not csvs:
        raise ValueError(f"El conjunto {paquete.get('name')!r} no tiene CSV")
    return max(csvs, key=lambda r: r.get("created") or "")


def _metadata(paquete: dict[str, Any], recurso: dict[str, Any]) -> dict[str, Any]:
    return {
        "titulo": paquete.get("title"),
        "fuente": "GAD Municipal del cantón Cuenca, portal Cuenca en Datos",
        "pagina": f"{CKAN}/dataset/{paquete.get('name') or paquete.get('id')}",
        "datos": recurso.get("url"),
        "archivo": recurso.get("name"),
        "licencia": paquete.get("license_title") or "No indicada en el portal",
    }


def _paquete(descargar: red.Descargador, identificador: str) -> dict[str, Any]:
    url = f"{CKAN}/api/3/action/package_show?{urlencode({'id': identificador})}"
    if descargar is red.descargar:
        # La ficha es un JSON chico: si el portal no contesta en 30 s, no va a contestar.
        # Con la espera normal, un portal que no se deja alcanzar (como desde GitHub en
        # noviembre de 2026) gastaba 18 minutos de la tarea en reintentos.
        contenido = red.descargar(url, timeout=30, intentos=2)
    else:
        contenido = descargar(url)
    respuesta = json.loads(decodificar(contenido))
    if not respuesta.get("success"):
        raise ValueError(f"CKAN no devolvió el conjunto {identificador}")
    return respuesta["result"]


def _trazado_ide(
    descargar: red.Descargador, linea: str, publicadas: list[bytes]
) -> list[dict[str, Any]] | None:
    """Los trazados de una línea en la IDE, o None si la IDE no responde y hay que usar los
    ya publicados (que quedan en `publicadas`).

    La IDE es un extra: que no responda no debe tumbar rutas, horarios y paradas. Si los
    publicados tampoco se pueden bajar o no traen la línea, se lanza el error de la IDE."""
    url = trazados.url_ide(linea)
    try:
        if descargar is red.descargar:
            return trazados.parsear_ide(red.descargar(url, timeout=45, intentos=2))
        return trazados.parsear_ide(descargar(url))
    except Exception as error:
        if not red.es_error_de_red(error):
            raise
        try:
            if not publicadas:
                publicadas.append(descargar(trazados.LINEAS_PUBLICADAS))
            hay = trazados.ide_publicada(publicadas[0], linea)
        except Exception:
            hay = []
        if not hay:
            raise error from None
        print(
            f"[aviso] buses: la IDE no responde ({error}); la línea {linea} queda con su "
            "trazado ya publicado",
            file=sys.stderr,
        )
        return None


def obtener(descargar: red.Descargador = red.descargar) -> Resultado:
    fuentes = {}
    paquetes = {}
    for clave, identificador in DATASETS.items():
        paquete = _paquete(descargar, identificador)
        paquetes[clave] = paquete
        recurso = csv_mas_reciente(paquete)
        fuentes[clave] = (_metadata(paquete, recurso), decodificar(descargar(recurso["url"])))

    # El trazado de las líneas viene en un shapefile dentro del mismo conjunto de rutas.
    recurso_zip = trazados.zip_mas_reciente(paquetes["rutas"])
    lineas = {
        "type": "FeatureCollection",
        "metadata": {
            **_metadata(paquetes["rutas"], recurso_zip),
            "titulo": "Trazado de las líneas de bus y del tranvía",
            "nota": "Trazado publicado por el municipio en septiembre de 2022; algunas líneas "
            "han cambiado desde entonces. Las líneas 4 y 27 se toman de la IDE del Municipio, "
            "que coincide con el recorrido de 2026. Simplificado con 4 m de tolerancia.",
            "ide": trazados.IDE_PAGINA,
        },
        "features": trazados.parsear_shapefile(descargar(recurso_zip["url"])),
    }
    publicadas: list[bytes] = []  # se descargan una sola vez, si hacen falta
    sin_ide = []
    for linea in trazados.LINEAS_IDE:
        nuevas = _trazado_ide(descargar, linea, publicadas)
        if nuevas is None:
            sin_ide.append(linea)
            nuevas = trazados.ide_publicada(publicadas[0], linea)
        lineas["features"] = trazados.reemplazar_lineas(lineas["features"], nuevas)
    if sin_ide:
        lineas["metadata"]["ide_sin_respuesta"] = sin_ide
    lineas["metadata"]["trazados_pendientes"] = trazados.TRAZADOS_PENDIENTES
    # Los alargues que no tocan su línea se unen a ella por las calles (índice de Morlaco).
    # Sin el índice, se publican como vienen: la página no dibuja los que quedan sueltos.
    try:
        calles = json.loads(descargar(trazados.CALLES))
        lineas["features"], unidos = trazados.unir_alargues(lineas["features"], calles)
    except (OSError, ValueError):
        unidos = []
    if unidos:
        lineas["metadata"]["alargues_unidos_por_calles"] = unidos

    meta_rutas, texto_rutas = fuentes["rutas"]
    meta_recorridos, texto_recorridos = fuentes["recorridos"]
    meta_paradas, texto_paradas = fuentes["paradas"]

    rutas = parsear_rutas(texto_rutas)
    recorridos = parsear_recorridos(texto_recorridos)
    paradas, descartadas = parsear_paradas(texto_paradas)
    meta_paradas["descartadas"] = descartadas
    de_portal = len(paradas["features"])
    ide = _paradas_ide(descargar)
    if ide is None:
        ide = _paradas_ide_publicadas(descargar)
        meta_paradas["ide_sin_respuesta"] = True
        # Las publicadas ya vienen sin repetidas; se vuelven a filtrar por si cambió el portal.
    paradas["features"], repetidas = sumar_paradas_ide(paradas["features"], ide)
    meta_paradas["ide"] = {
        "capa": "dahp_movilidad:paradas_bus_total",
        "pagina": trazados.IDE_PAGINA,
        "sumadas": len(paradas["features"]) - de_portal,
        "repetidas": repetidas,
        "nota": "Paradas de la IDE del Municipio sin una del portal a menos de "
        f"{MISMA_PARADA_M} m. "
        "La IDE no dice qué líneas paran en cada una.",
    }
    paradas = {"type": "FeatureCollection", "metadata": meta_paradas, **paradas}

    archivos_gtfs, resumen_gtfs = gtfs.construir(rutas, lineas["features"], paradas["features"])

    return Resultado(
        archivos={
            "buses/rutas.json": {"metadata": meta_rutas, "rutas": rutas},
            "buses/recorridos.json": {"metadata": meta_recorridos, "recorridos": recorridos},
            "buses/paradas.geojson": paradas,
            "buses/lineas.geojson": lineas,
            "gtfs/cuenca-buses.zip": gtfs.a_zip(archivos_gtfs),
        },
        resumen={
            "trazados": len(lineas["features"]),
            "rutas": len(rutas),
            "lineas": len({r["linea"] for r in rutas}),
            "lineas_con_recorrido": len(recorridos),
            "paradas": len(paradas["features"]),
            "paradas_descartadas": descartadas,
            "paradas_ide": len(paradas["features"]) - de_portal,
            "gtfs": resumen_gtfs,
        },
    )
