"""Bus lines to the rural parishes, from the website of Consorcio SIR (Movilízate).

The city only publishes the urban lines as open data (1 to 34, 50, 100…). The ones that go to the
parishes (Nulti, Llacao, Sidcay, Turi, Baños, Tarqui…) are on the «Empresas de Transporte» page
of sircuenca.com: each line has a route PDF (a map and, sometimes, the timetable) and a stops PDF
(the list, outbound and return).

Only what the PDFs say as text is stored, without guessing:

- the times of the first and last bus, only if the route PDF has them (most carry the map and a
  slogan, without a timetable);
- the stops in order, by name: the PDFs do not say where each one is, so they do not go on the
  map;
- the link to each PDF, for whoever wants to see the map.

The page sometimes links the PDF of another line (the stops of «Nero» are line 6's, and Gruta,
Capulispamba and Ucubamba link the same PDF of Turi). That is why a stops PDF shared by several
lines, or titled after an urban line, is discarded; and only the pages of a route PDF whose title
is this line are used.
"""

from __future__ import annotations

import difflib
import html
import re
import urllib.error
from collections import Counter
from dataclasses import dataclass
from typing import Any

from morlaco import network
from morlaco.common import SourceResult, clean, clock, decode, proper_name, strip_accents
from morlaco.sources.base import Source
from morlaco.sources.pdf import open_pdf, pdf_text

BASE = "https://sircuenca.com"
PAGE = f"{BASE}/index.php/es/features/empresas-de-transporte"
FILE = "buses/parroquiales.json"

_CARD = re.compile(
    r"<h2[^>]*>(?P<company>.*?)</h2>"
    r"|>\s*(?P<units>\d+)\s*(?:</\w+>\s*)*(?:&nbsp;|\xa0|\s)*Unidades"
    r"|>\s*LINEA\s*(?P<line>[^<]+)<"
    r'|<a href="(?P<pdf>[^"]+\.pdf)"[^>]*>(?P<button>.*?)</a>',
    re.S | re.I,
)
_TAG = re.compile(r"<[^>]+>")
_DAYS = {
    "lunes a viernes": "lunes_viernes",
    "sabado": "sabados",
    "sabados": "sabados",
    "domingo": "domingos",
    "domingos": "domingos",
}
_SCHEDULE = re.compile(
    r"(lunes a viernes|s[aá]bados?|domingos?)\s*\n\s*(\d{1,2}:\d{2})\s*a\s*(\d{1,2}:\d{2})",
    re.I,
)
_ORIGIN_DESTINATION = re.compile(r"^([A-ZÑ. ]+?) - ([A-ZÑ. ]+?)(?: IDA Y VUELTA)?$")
_RETURN_HEADINGS = ("REGRESO", "RETORNO", "VUELTA")
_HEADINGS = {"IDA", *_RETURN_HEADINGS}
_CODE = re.compile(r"^\d{2,4}\s+(?=\S)")

#: Left, top, right and bottom of a text on the page.
Box = tuple[float, float, float, float]


@dataclass
class LineCard:
    """A line as the page shows it: its company and its two PDFs."""

    company: str | None
    units: int | None
    line: str
    route_pdf: str | None = None
    stops_pdf: str | None = None


def parse_page(content: bytes) -> list[LineCard]:
    """The lines of the page, in order."""
    cards: list[LineCard] = []
    company: str | None = None
    units: int | None = None
    current: LineCard | None = None
    for m in _CARD.finditer(decode(content)):
        if m.group("company") is not None:
            company, units, current = _text(m.group("company")) or None, None, None
        elif m.group("units"):
            units = int(m.group("units"))
        elif m.group("line"):
            current = LineCard(company, units, _text(m.group("line")))
            cards.append(current)
        elif m.group("pdf") and current is not None:
            link = _absolute(m.group("pdf"))
            if "PARADAS" in _text(m.group("button")).upper():
                current.stops_pdf = current.stops_pdf or link
            else:
                current.route_pdf = current.route_pdf or link
    return cards


def _text(fragment: str) -> str:
    return clean(html.unescape(_TAG.sub(" ", fragment)))


def _absolute(link: str) -> str:
    if link.startswith("http"):
        return link
    return BASE + "/" + re.sub(r"/+", "/", link).lstrip("/")


def is_rural(name: str) -> bool:
    """Urban lines have a number (5, 13 Tejar, 1B); rural ones, only a name."""
    return not re.search(r"\d", name)


def _normal(text: str) -> str:
    return " ".join(re.sub(r"[^A-Z0-9 ]", " ", strip_accents(text).upper()).split())


def is_this_line(title: str, line: str) -> bool:
    """Is the title of the PDF's page («LA CÁRCEL», «BAGUANCHI DEL VALLLE») this line?"""
    t, n = _normal(title), _normal(line)
    if not t or not n:
        return False
    if n in t.split(" - ")[0] or t in n:
        return True
    return difflib.SequenceMatcher(None, t, n).ratio() >= 0.85


# ---------------------------------------------------------------- stops PDF


def read_stops(content: bytes) -> dict[str, list[str]]:
    """The outbound and return stops of a stops PDF, in order.

    There are two formats: a bulleted list in two columns, and a table in which each stop is
    preceded by its code ("496 PAN DE AZUCAR"). A row without bullet or code continues the
    previous stop (a long name split in two).
    """
    columns: dict[str, list[str]] = {"ida": [], "regreso": []}
    with open_pdf(content) as document:
        for page in document:
            _StopsPage(_texts(page)).add_to(columns)
    return {k: [name for s in stops if (name := stop_name(s))] for k, stops in columns.items()}


def stop_name(text: str) -> str:
    """«LA Y» -> «La Y» (the junction, not the conjunction); without stray brackets or commas."""
    name = proper_name(re.sub(r"[\]\[;,:]+$", "", text.strip()))
    return re.sub(r"\b([Ll]a) y(?=\d*\b)", r"\1 Y", name)


def _texts(page: Any) -> list[tuple[Box, str]]:
    """Every text of a PDF page, with its position."""
    return [
        (span["bbox"], text)
        for block in page.get_text("dict")["blocks"]
        for row in block.get("lines", [])
        for span in row["spans"]
        if (text := clean(span["text"]))
    ]


def _is_bullet(text: str) -> bool:
    return len(text) == 1 and not text.isalnum()


class _StopsPage:
    """A page of a stops PDF: an outbound column and, beside it, a return one."""

    def __init__(self, texts: list[tuple[Box, str]]) -> None:
        headings = {t.upper(): box for box, t in texts if t.upper() in _HEADINGS}
        self._body = self._below(texts, headings) if "IDA" in headings else []
        self._split = self._column_split(headings)
        self._bullets = [box for box, t in self._body if _is_bullet(t)]
        self._has_codes = sum(bool(_CODE.match(t)) for _, t in self._body) > len(self._body) / 2

    @staticmethod
    def _below(texts: list[tuple[Box, str]], headings: dict[str, Box]) -> list[tuple[Box, str]]:
        """The texts under the headings, without the title of the line."""
        bottom = max(box[3] for box in headings.values())
        return [
            (box, t)
            for box, t in texts
            if box[1] >= bottom - 1
            and t.upper() not in _HEADINGS
            and not re.match(r"L[ÍI]NEA\b", t.upper())
        ]

    def _column_split(self, headings: dict[str, Box]) -> float:
        """The x between the outbound and the return column: the widest gap among the left edges
        of the text. Without a return heading, everything is outbound."""
        heading = next((headings[h] for h in _RETURN_HEADINGS if h in headings), None)
        if heading is None:
            return float("inf")
        edges = sorted({round(box[0]) for box, _ in self._body})
        gaps = [(b - a, (a + b) / 2) for a, b in zip(edges, edges[1:], strict=False)]
        width, middle = max(gaps, default=(0, heading[0] - 10))
        return middle if width > 40 else heading[0] - 10

    def add_to(self, columns: dict[str, list[str]]) -> None:
        """Adds the stops of this page, in reading order, to those of the previous pages."""
        for box, text in sorted(self._body, key=lambda x: (self._column(x[0]), x[0][1], x[0][0])):
            if _is_bullet(text):
                continue
            stops = columns[self._column(box)]
            text = text.lstrip("•· ").strip()
            if self._has_codes:
                is_new = bool(_CODE.match(text))
                text = _CODE.sub("", text)
            else:
                is_new = self._has_bullet(box)
            if not text:
                continue
            if is_new or not stops:
                stops.append(text)
            elif stops[-1].endswith("-"):
                stops[-1] = stops[-1][:-1] + text
            else:
                stops[-1] += " " + text

    def _column(self, box: Box) -> str:
        return "regreso" if box[0] >= self._split else "ida"

    def _has_bullet(self, box: Box) -> bool:
        middle = (box[1] + box[3]) / 2
        return any(
            abs((b[1] + b[3]) / 2 - middle) < 4 and self._column(b) == self._column(box)
            for b in self._bullets
        )


def _stops_title(content: bytes) -> str | None:
    """The «LÍNEA X» of the stops PDF («LINEA 6», «LÍNEA Nulti»)."""
    m = re.search(r"L[ÍI]NEA\s+([^\n]+)", pdf_text(content), re.I)
    return clean(m.group(1)) if m else None


# ---------------------------------------------------------------- route PDF


def read_route(content: bytes, line: str) -> list[dict[str, Any]]:
    """The directions of a route PDF: their path and, if stated, the timetable.

    Each page is a direction. Only the pages titled after this line (some PDFs have a page of
    another line) and with a path or a timetable are used.
    """
    with open_pdf(content) as document:
        pages = [page.get_text() for page in document]
    return [direction for text in pages if (direction := _read_route_page(text, line))]


def _read_route_page(text: str, line: str) -> dict[str, Any] | None:
    rows = [row for r in text.splitlines() if (row := clean(r))]
    for i, row in enumerate(rows):
        m = re.match(r"^L[ÍI]NEA\b\s*(.*)$", row, re.I)
        if not m:
            continue
        rest = rows[i + 1 :]
        title = m.group(1) or (rest.pop(0) if rest else "")
        if not is_this_line(title, line):
            return None
        path = _path(rest)
        schedules = _schedules(text)
        if not path and not schedules:
            return None
        return {"recorrido": path, "horarios": schedules}
    return None


def _path(rows: list[str]) -> str | None:
    """«LA RAYA - CHOLA» + «CUENCANA» -> «La Raya – Chola Cuencana». Only if it reads clearly.

    The path takes one or two rows under the title; the longest one that is «origin -
    destination» with only letters is kept (a second row with numbers is not part of it).
    """
    best = None
    joined = ""
    for row in rows[:2]:
        if re.match(r"(?i)^(lunes|s[aá]bado|domingo|horario|.?trabajamos)", row):
            break
        joined = clean(f"{joined} {row}")
        if joined.count(" - ") == 1 and _ORIGIN_DESTINATION.match(strip_accents(joined).upper()):
            origin, destination = (clean(p) for p in joined.split(" - "))
            destination = re.sub(r"(?i)\s+IDA Y VUELTA$", "", destination)
            best = f"{proper_name(origin)} – {proper_name(destination)}"
    return best


def _schedules(text: str) -> dict[str, dict[str, str]]:
    schedules: dict[str, dict[str, str]] = {}
    for day, begin, end in _SCHEDULE.findall(text):
        key = _DAYS.get(strip_accents(day).lower())
        if key and key not in schedules:
            schedules[key] = {"primer_bus": clock(begin) or begin, "ultimo_bus": clock(end) or end}
    return schedules


# ---------------------------------------------------------------- the source


class _LineReader:
    """Reads the PDFs of each card, noting which ones were missing or discarded."""

    def __init__(self, download: network.Downloader, cards: list[LineCard]) -> None:
        self._download = download
        self._uses = Counter(card.stops_pdf for card in cards if card.stops_pdf)
        self.missing: list[str] = []
        self.discarded: list[dict[str, str]] = []

    def read(self, card: LineCard) -> dict[str, Any]:
        directions = self._directions(card)
        stops_pdf, stops = self._stops(card)
        return {
            "linea": proper_name(card.line),
            "empresa": proper_name(card.company or ""),
            "unidades_empresa": card.units,
            "sentidos": directions,
            "paradas": stops,
            "pdf_ruta": card.route_pdf,
            "pdf_paradas": stops_pdf,
        }

    def _directions(self, card: LineCard) -> list[dict[str, Any]]:
        if card.route_pdf and (pdf := self._pdf(card.route_pdf)):
            return read_route(pdf, card.line)
        return []

    def _stops(self, card: LineCard) -> tuple[str | None, dict[str, list[str]]]:
        """The stops PDF of the line (None if it is another line's) and its stops."""
        none: dict[str, list[str]] = {"ida": [], "regreso": []}
        url = card.stops_pdf
        if not url:
            return url, none
        if self._uses[url] > 1:
            self._discard(card, url, "el mismo PDF de paradas está enlazado en varias líneas")
            return None, none
        pdf = self._pdf(url)
        if not pdf:
            return url, none
        title = _stops_title(pdf)
        if title and not is_rural(title):
            self._discard(card, url, f"el PDF de paradas es de la línea {title}")
            return None, none
        return url, read_stops(pdf)

    def _discard(self, card: LineCard, url: str, reason: str) -> None:
        self.discarded.append({"linea": card.line, "pdf": url, "motivo": reason})

    def _pdf(self, url: str) -> bytes | None:
        """The PDF, or None if the page links it but it no longer exists (a 4xx error)."""
        try:
            return self._download(url)
        except urllib.error.HTTPError as error:
            if error.code >= 500:
                raise
            self.missing.append(url)
            return None


class RuralBusesSource(Source):
    """Bus lines to the rural parishes."""

    key = "parroquiales"

    def fetch(self) -> SourceResult:
        cards = parse_page(self._download(PAGE))
        if not cards:
            raise ValueError("la página de empresas de transporte no trae ninguna línea")
        reader = _LineReader(self._download, cards)
        lines = [reader.read(card) for card in cards if is_rural(card.line)]
        lines.sort(key=lambda x: (strip_accents(x["linea"]).lower(), x["empresa"]))
        data = {
            "metadata": {
                "titulo": "Líneas de bus a las parroquias",
                "fuente": "Consorcio SIR Cuenca (Movilízate) y Cámara de Transporte de Cuenca",
                "pagina": PAGE,
                "nota": "Lo que dicen como texto los PDF de cada línea, publicados entre agosto y "
                "octubre de 2024. El horario es el del primer y el último bus y solo está si el "
                "PDF lo trae. Las paradas van en orden y por su nombre: los PDF no dicen dónde "
                "queda cada una. Las líneas urbanas están en buses/rutas.json (Municipio).",
                "pdf_descartados": reader.discarded,
                "pdf_no_disponibles": reader.missing,
            },
            "lineas": lines,
        }
        return SourceResult(
            files={FILE: data},
            summary={
                "lineas": len(lines),
                "con_horario": sum(any(d["horarios"] for d in x["sentidos"]) for x in lines),
                "con_paradas": sum(any(x["paradas"].values()) for x in lines),
            },
        )
