"""First and last bus of each line, from the table of Consorcio SIR and the Cámara de Transporte.

On 1 October 2025 Consorcio SIR Cuenca and the Cámara de Transporte issued a statement: the
evening service ends around 20:00. Along with it, an «HORARIOS» button links a PDF with the first
and the last shift ("turno") of each line (which terminal it leaves from and when, and when it
ends). The city's open timetables (rutas.json) date from March 2025 and say many lines run until
21:00 or 22:00.

This source reads the table as it comes and matches it with the city's lines:

- by number («7» with «7»; «13T» with the 13 to Tejar and «13M» with the 13B to Mall del Río,
  depending on the terminals they share);
- rural ones, by their name among the city's terminals («Nulti» with the 34) or by sharing both
  terminals («Turi SP», San Pedro – Centenario, with the 11B).

For each of the city's directions it stores the time of the last bus leaving its terminal. The
table often calls a terminal by another name («Salesianos», «Eloy Alfaro»), so where the bus is
headed and the first and last stops of the published path (recorridos.json) are looked at too. If
the direction is still not recognized, it stores the later of the two and flags it (exacto:
false). The app
and the website never extend a timetable with this: they only shorten it.
"""

from __future__ import annotations

import difflib
import html
import json
import re
from typing import Any

import pymupdf

from morlaco.common import SourceResult, clean, clock, decode, strip_accents
from morlaco.sources.base import Source
from morlaco.sources.pdf import open_pdf

BASE = "https://sircuenca.com"
NEWS = f"{BASE}/index.php/es/j-stuff/18-noticias"
PUBLISHED_ROUTES = "https://nezusas.github.io/morlaco/datos/buses/rutas.json"
PUBLISHED_PATHS = "https://nezusas.github.io/morlaco/datos/buses/recorridos.json"
FILE = "buses/turnos.json"

_BUTTON = re.compile(r'<a\s[^>]*href="(?P<pdf>[^"]+\.pdf)"[^>]*>\s*HORARIOS?\s*</a>', re.I)
_PLACE_AND_TIME = re.compile(r"^(?P<place>.*?)[:\s]+(?P<time>\d{1,2}:\d{2})\s*$")
_FILLER_WORDS = {
    "DE", "DEL", "LA", "EL", "LOS", "LAS", "Y", "C", "M", "T", "P", "CC", "SAN", "STA",
}  # fmt: skip
# How many stops at each end of a path can give their name to its terminal.
_END_STOPS = 5
# What the table calls a terminal when it shares no word with the city's name for it. Both places
# are at the end of line 4 in Narancay (OpenStreetMap ways 595936557 and 681235884).
_OTHER_NAMES = {"PLATAFORMA DE NARANCAY": ("Super Akí", "P. Itinerante")}


def table_link(page: bytes) -> str | None:
    """The address of the PDF behind the «HORARIOS» button of the news page."""
    found = _BUTTON.search(decode(page))
    if not found:
        return None
    link = html.unescape(found["pdf"])
    return link if link.startswith("http") else BASE + "/" + link.lstrip("/")


def read_table(content: bytes) -> tuple[str | None, list[dict[str, Any]]]:
    """The date of the PDF and, for each line, its first and last shifts."""
    with open_pdf(content) as document:
        text = "\n".join(page.get_text() for page in document)
        created = _creation_date(document)
    blocks = re.split(r"^\s*L[íi]nea\s+", text, flags=re.M)[1:]
    return created, [line for block in blocks if (line := _read_line(block))]


def _creation_date(document: pymupdf.Document) -> str | None:
    created = re.match(r"D:(\d{4})(\d{2})(\d{2})", document.metadata.get("creationDate") or "")
    return "-".join(created.groups()) if created else None


def _read_line(block: str) -> dict[str, Any] | None:
    """One line of the table, or None if its block has no shifts."""
    name, *rows = [clean(r) for r in block.splitlines() if clean(r)]
    section = None
    first: list[dict[str, str]] = []
    last: list[dict[str, str]] = []
    for row in rows:
        if re.match(r"1\s*°?\s*Turno", row, re.I):
            section = "first"
            continue
        if re.match(r"[ÚU]ltimo\s+Turno", row, re.I):
            section = "last"
            continue
        found = _PLACE_AND_TIME.match(row)
        place = found["place"].strip(" :") if found else ""
        if not place:
            continue
        time = clock(found["time"])
        if section == "first":
            first.append({"desde": place, "hora": time})
        elif section == "last" and re.match(r"Inicio\s", place, re.I):
            last.append({"desde": re.sub(r"^Inicio\s+", "", place, flags=re.I), "sale": time})
        elif section == "last" and re.match(r"Finalizaci[óo]n\s", place, re.I) and last:
            last[-1]["hasta"] = re.sub(r"^Finalizaci[óo]n\s+", "", place, flags=re.I)
            last[-1]["llega"] = time
    return {"nombre": name, "primer_bus": first, "ultimo_bus": last} if first or last else None


def _words(place: str | None) -> list[str]:
    cleaned = re.sub(r"[^A-Z0-9 ]", " ", strip_accents(place or "").upper())
    return [w for w in cleaned.split() if w not in _FILLER_WORDS and len(w) > 1]


def same_place(a: str | None, b: str | None) -> bool:
    """«T. Ordóñez» is «TOMAS ORDONIEZ»; «Trigales» is «TRIGALES ALTOS»."""
    words_a, words_b = _words(a), _words(b)
    if not words_a or not words_b:
        return False
    shorter, longer = sorted((words_a, words_b), key=len)
    return all(
        any(difflib.SequenceMatcher(None, x, y).ratio() >= 0.82 for y in longer) for x in shorter
    )


class LineMatcher:
    """Finds which of the city's lines each line of the table is."""

    def __init__(self, routes: list[dict[str, Any]]) -> None:
        self._terminals: dict[str, list[str]] = {}
        for route in routes:
            terminals = self._terminals.setdefault(str(route["linea"]), [])
            for terminal in (route.get("origen"), route.get("destino")):
                if terminal and terminal not in terminals:
                    terminals.append(terminal)

    def match(self, lines: list[dict[str, Any]]) -> dict[str, str]:
        """For each name in the table, the city's line it is (if recognized).

        If two names fall on the same line of the city, the surer one wins; on a tie, neither.
        """
        options: dict[str, list[tuple[int, str]]] = {}
        for line in lines:
            if found := self._best(line):
                city_line, confidence = found
                options.setdefault(city_line, []).append((confidence, line["nombre"]))
        pairs: dict[str, str] = {}
        for city_line, names in options.items():
            names.sort(reverse=True)
            if len(names) == 1 or names[0][0] > names[1][0]:
                pairs[names[0][1]] = city_line
        return pairs

    def _best(self, line: dict[str, Any]) -> tuple[str, int] | None:
        """The city's line that shares the most terminals, and how far to trust it."""
        candidates, minimum, confidence = self._candidates(line["nombre"])
        ranking = sorted(((self._shared(line, c), c) for c in candidates), reverse=True)
        if not ranking or ranking[0][0] < minimum:
            return None
        if len(ranking) > 1 and ranking[1][0] == ranking[0][0] and minimum:
            return None  # two lines equally alike: do not guess
        return ranking[0][1], confidence

    def _candidates(self, name: str) -> tuple[list[str], int, int]:
        """The city's lines it could be, how many terminals they must share, and the confidence."""
        number = re.fullmatch(r"(\d+)\s*([A-Za-z]?)", name)
        if number and not number[2] and number[1] in self._terminals:
            return [number[1]], 0, 4
        if number:
            return [c for c in self._terminals if re.fullmatch(number[1] + r"[A-Z]?", c)], 1, 2
        key = r"\b" + re.escape(strip_accents(name).upper()) + r"\b"
        by_name = [
            city_line
            for city_line, terminals in self._terminals.items()
            if any(re.search(key, strip_accents(t)) for t in terminals)
        ]
        if len(by_name) == 1:
            return by_name, 0, 3
        return list(self._terminals), 2, 1

    def _shared(self, line: dict[str, Any], city_line: str) -> int:
        """How many of the city line's terminals appear in this line of the table."""
        own = [shift["desde"] for shift in line["primer_bus"] + line["ultimo_bus"]]
        return sum(any(same_place(t, o) for o in own) for t in self._terminals[city_line])


Shift = dict[str, str]


def _only(shifts: list[Shift]) -> Shift | None:
    return shifts[0] if len(shifts) == 1 else None


def _is_any(place: str | None, names: list[str]) -> bool:
    return any(same_place(place, name) for name in names)


class DirectionShifts:
    """Finds which last shift of a line of the table is the one of each of the city's directions."""

    def __init__(self, line: dict[str, Any], paths: dict[str, list[str]] | None = None) -> None:
        """`paths` has the stops of each direction of the line ("sentidos" in recorridos.json)."""
        self._shifts = [shift for shift in line["ultimo_bus"] if shift.get("sale")]
        self._paths = paths or {}

    def last_buses(self, routes: list[dict[str, Any]]) -> list[tuple[str | None, bool]]:
        """For each direction of the line, when its last bus leaves and whether it is certain."""
        found = [self._of(route) for route in routes]
        if len(routes) == len(self._shifts) == 2:
            for this, other in ((0, 1), (1, 0)):
                # One direction is known, so the other shift is the other direction's.
                if found[this] is None and found[other] is not None:
                    found[this] = _only([s for s in self._shifts if s is not found[other]])
        latest = max((s["sale"] for s in self._shifts), default=None)
        return [(shift["sale"], True) if shift else (latest, False) for shift in found]

    def _of(self, route: dict[str, Any]) -> Shift | None:
        """The shift of one direction, from the surest clue to the least; None if none is."""
        origins = self._names(route.get("origen"))
        destinations = self._names(route.get("destino"))
        for shift in self._shifts:
            if _is_any(shift["desde"], origins):
                return shift
        others = [s for s in self._shifts if not _is_any(s["desde"], destinations)]
        if destinations and len(others) == 1 < len(self._shifts):
            return others[0]
        headed_there = [s for s in self._shifts if _is_any(s.get("hasta"), destinations)]
        return _only(headed_there) or self._by_path(route.get("sentido") or "")

    @staticmethod
    def _names(terminal: str | None) -> list[str]:
        return [terminal, *_OTHER_NAMES.get(terminal, ())] if terminal else []

    def _by_path(self, direction: str) -> Shift | None:
        """The only shift that leaves from the path's first stops or arrives at its last ones."""
        stops = self._paths.get(direction, [])
        start, end = stops[:_END_STOPS], stops[-_END_STOPS:]
        return _only(
            [s for s in self._shifts if _is_any(s["desde"], start) or _is_any(s.get("hasta"), end)]
        )


class BusDutiesSource(Source):
    """First and last bus of each line."""

    key = "turnos"

    def fetch(self) -> SourceResult:
        pdf = table_link(self._download(NEWS))
        if not pdf:
            raise ValueError("la página de noticias del Consorcio SIR ya no enlaza «HORARIOS»")
        created, lines = read_table(self._download(pdf))
        if not lines:
            raise ValueError("el PDF de horarios no trae ninguna línea")
        routes = json.loads(self._download(PUBLISHED_ROUTES))["rutas"]
        pairs = LineMatcher(routes).match(lines)
        paths = json.loads(self._download(PUBLISHED_PATHS))["recorridos"]
        directions = self._directions(lines, routes, pairs, paths)
        data = {
            "metadata": {
                "titulo": "Primer y último bus de cada línea",
                "fuente": "Consorcio SIR Cuenca (Movilízate) y Cámara de Transporte de Cuenca",
                "pagina": NEWS,
                "pdf": pdf,
                "fecha": created,
                "nota": (
                    "Tabla publicada con el comunicado del 1 de octubre de 2025: el servicio de "
                    "noche termina hacia las 20:00. No dice si cambia el fin de semana, así que "
                    "solo se usa para recortar el último bus de los horarios del Municipio."
                ),
            },
            "lineas": [{**x, "linea_municipio": pairs.get(x["nombre"])} for x in lines],
            "rutas": directions,
        }
        return SourceResult(
            files={FILE: data},
            summary={
                "lineas": len(lines),
                "emparejadas": len(pairs),
                "sentidos": len(directions),
                "sin_punta": sum(not d["exacto"] for d in directions),
            },
        )

    @staticmethod
    def _directions(
        lines: list[dict[str, Any]],
        routes: list[dict[str, Any]],
        pairs: dict[str, str],
        paths: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """The last bus of each of the city's directions whose line was matched."""
        by_name = {line["nombre"]: line for line in lines}
        by_city_line = {city_line: by_name[name] for name, city_line in pairs.items()}
        stops = {str(path["linea"]): path["sentidos"] for path in paths}
        by_route: dict[str, list[dict[str, Any]]] = {}
        for route in routes:
            by_route.setdefault(str(route["linea"]), []).append(route)
        directions = []
        for city_line, own_routes in by_route.items():
            line = by_city_line.get(city_line)
            if not line:
                continue
            last_buses = DirectionShifts(line, stops.get(city_line)).last_buses(own_routes)
            for route, (last_bus, exact) in zip(own_routes, last_buses, strict=True):
                if last_bus:
                    directions.append(
                        {
                            "linea": city_line,
                            "sentido": route.get("sentido"),
                            "ultimo_bus": last_bus,
                            "exacto": exact,
                        }
                    )
        return directions
