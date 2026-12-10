"""Garbage collection zones and schedules of EMAC EP.

EMAC publishes a Google map ("Mapa Zonas de Recolección") with one polygon per zone and its
frequency in the description, for example "Lunes - Miércoles - Viernes HORARIO: 20h00 a 24h00".
That map can be exported as KML, which is what is read here.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Any

from morlaco import calendars
from morlaco.common import DAY_NAME, WEEKDAYS, SourceResult, clean, strip_accents
from morlaco.sources.base import Source

PAGE = "https://emac.gob.ec/mapa-zonas-de-recoleccion/"
MAP_ID = "1pEmUUwoPnYQ9kcz8_V5rmIn0O6iGpQI"
KML_URL = f"https://www.google.com/maps/d/kml?mid={MAP_ID}&forcekml=1"

# According to EMAC's service page, recyclables (light-blue bag) are collected on Wednesdays and
# Thursdays.
RECYCLING_DAYS = (3, 4)

_NS = "{http://www.opengis.net/kml/2.2}"
_SCHEDULE = re.compile(r"(\d{1,2})\s*h\s*(\d{2})\s*a\s*(\d{1,2})\s*h\s*(\d{2})", re.IGNORECASE)
_DAY = re.compile(r"lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo", re.IGNORECASE)
_ZONE = re.compile(r"zona\s*(\d+)", re.IGNORECASE)
_HTML_TAG = re.compile(r"<[^>]+>")


def parse_frequency(text: str) -> dict[str, Any]:
    """'Martes - Jueves - Sábado HORARIO: 08h00 a 12h00' -> days and hours."""
    schedule = _SCHEDULE.search(text)
    if not schedule:
        raise ValueError(f"No se reconoce el horario en {text!r}")
    iso_days = sorted(
        {WEEKDAYS[strip_accents(d.lower())] for d in _DAY.findall(text[: schedule.start()])}
    )
    if not iso_days:
        raise ValueError(f"No se reconocen los días en {text!r}")
    h1, m1, h2, m2 = schedule.groups()
    recycling = next((d for d in iso_days if d in RECYCLING_DAYS), None)
    return {
        "dias": [DAY_NAME[d] for d in iso_days],
        "dias_iso": iso_days,
        "desde": f"{int(h1):02d}:{m1}",
        "hasta": f"{int(h2):02d}:{m2}",
        "dia_reciclaje": DAY_NAME[recycling] if recycling else None,
    }


def parse_kml(content: bytes) -> dict[str, Any]:
    """Turns the KML of EMAC's map into a GeoJSON FeatureCollection, sorted by zone."""
    features = [_zone_feature(p) for p in ET.fromstring(content).iter(f"{_NS}Placemark")]
    if not features:
        raise ValueError("El KML no tiene zonas")
    features.sort(key=lambda f: f["properties"]["zona"])
    return {
        "type": "FeatureCollection",
        "metadata": {
            "titulo": "Zonas y horarios de recolección de basura",
            "fuente": "EMAC EP",
            "pagina": PAGE,
            "datos": KML_URL,
            # As stated for the dataset "Mapa Zonas de Recolección" in the Cuenca en Datos portal.
            "licencia": "Creative Commons Non-Commercial (Cualquiera)",
            "nota": "La funda celeste (reciclables) se recoge los miércoles o los jueves, "
            "según la zona; dia_reciclaje indica cuál.",
        },
        "features": features,
    }


def _zone_feature(placemark: ET.Element) -> dict[str, Any]:
    extended_data = {
        d.get("name"): clean(d.findtext(f"{_NS}value")) for d in placemark.iter(f"{_NS}Data")
    }
    # Some zones have no name and carry it in the extended data (DESCRIPCIO).
    name = clean(placemark.findtext(f"{_NS}name")) or extended_data.get("DESCRIPCIO", "")
    zone = _ZONE.search(name)
    if not zone:
        raise ValueError(f"No se reconoce el número de zona en {name!r}")
    description = clean(_HTML_TAG.sub(" ", placemark.findtext(f"{_NS}description") or ""))
    frequency = extended_data.get("FRECUENCIA") or description
    number = int(zone.group(1))
    return {
        "type": "Feature",
        "properties": {
            "zona": number,
            "nombre": f"Zona {number}",
            **parse_frequency(frequency),
            "texto_original": frequency,
        },
        "geometry": _geometry(placemark),
    }


def _geometry(placemark: ET.Element) -> dict[str, Any]:
    polygons = [_polygon(p) for p in placemark.iter(f"{_NS}Polygon")]
    if not polygons:
        raise ValueError("La zona no tiene polígono")
    if len(polygons) == 1:
        return {"type": "Polygon", "coordinates": polygons[0]}
    return {"type": "MultiPolygon", "coordinates": polygons}


def _polygon(element: ET.Element) -> list[list[list[float]]]:
    coordinates = f"{_NS}LinearRing/{_NS}coordinates"
    rings = [_ring(element.findtext(f"{_NS}outerBoundaryIs/{coordinates}"))]
    for inner in element.findall(f"{_NS}innerBoundaryIs"):
        rings.append(_ring(inner.findtext(coordinates)))
    return rings


def _ring(text: str | None) -> list[list[float]]:
    points = []
    for coordinates in (text or "").split():
        lon, lat = coordinates.split(",")[:2]
        points.append([round(float(lon), 6), round(float(lat), 6)])
    if len(points) < 3:
        raise ValueError("Polígono con menos de 3 puntos")
    if points[0] != points[-1]:
        points.append(points[0])
    return points


class GarbageSource(Source):
    """Garbage collection zones, with a calendar for each one."""

    key = "recoleccion"

    def fetch(self) -> SourceResult:
        zones = parse_kml(self._download(KML_URL))
        properties = [feature["properties"] for feature in zones["features"]]
        calendar_files = {
            calendars.file_name(zone["zona"]): calendars.zone_calendar(zone) for zone in properties
        }
        numbers = [zone["zona"] for zone in properties]
        return SourceResult(
            files={"recoleccion/zonas.geojson": zones, **calendar_files},
            summary={
                "zonas": len(numbers),
                "numeros": numbers,
                "calendarios": len(calendar_files),
            },
        )
