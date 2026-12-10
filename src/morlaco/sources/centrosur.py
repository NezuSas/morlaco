"""Scheduled power cuts of Centro Sur, the electric company.

Centro Sur publishes, on its scheduled cuts page, one PDF per day with a table: feeder, address,
start time, end time and work to be done. The PDF has real text, so the table can be read
directly.

Note: as of November 2026 the page had not been updated since 6 July 2026. That is why the result
includes the date of the last publication, so whoever uses the data knows how fresh it is.

Since October 2026 Centro Sur also publishes loose timetables (PDF posters, without a table) on
its "Programación de cortes" page and in its media library. Those cannot be read cut by cut, but
it is possible to know their day, which provinces they cover and whether they mention Cuenca:
they go in "otras_publicaciones".
"""

from __future__ import annotations

import json
import re
import urllib.error
from datetime import date, timedelta
from typing import Any
from urllib.parse import urljoin

from morlaco import network
from morlaco.common import MONTHS, SourceResult, clean, clock, decode, strip_accents
from morlaco.sources.base import Source
from morlaco.sources.pdf import pdf_tables, pdf_text

PAGE = "https://www.centrosur.gob.ec/suspensiones-programadas/"
POSTERS_PAGE = "https://www.centrosur.gob.ec/intermedia-programacion/"
# WordPress API of the site: the uploaded PDFs, newest first.
MEDIA_API = (
    "https://www.centrosur.gob.ec/wp-json/wp/v2/media?mime_type=application/pdf"
    "&orderby=date&order=desc&per_page=30&_fields=date,source_url,title"
)
RECENT_DAYS = 60
MAX_POSTERS = 6

_UPLOAD = re.compile(
    r"""https?://www\.centrosur\.gob\.ec/wp-content/uploads/(\d{4})/(\d{2})/[^"'\s<>#?]+\.pdf""",
    re.IGNORECASE,
)
_OUTAGE_WORDS = re.compile(r"mantenimiento|corte|suspensi|interrupci|trabajos programados", re.I)
_HOUR_RANGE = re.compile(r"\d{1,2}[:h]\d{2}\s*(?:a|-|–|hasta)\s*\d{1,2}[:h]\d{2}", re.I)
# Cantons in Centro Sur's area, to tell which province a poster is about.
PROVINCES = {
    "Azuay": [
        "cuenca", "gualaceo", "paute", "sigsig", "chordeleg", "giron", "santa isabel", "nabon",
        "san fernando", "pucara", "sevilla de oro", "guachapala", "ponce enriquez",
    ],
    # Without "la troncal": it clashes with the Troncal Amazónica road in Morona's posters.
    "Cañar": ["azogues", "biblian", "deleg", "el tambo", "suscal"],
    "Morona Santiago": [
        "morona", "macas", "gualaquiza", "limon indanza", "sucua", "logrono", "san juan bosco",
        "huamboya", "palora", "pablo sexto", "taisha", "tiwintza", "mendez",
    ],
}  # fmt: skip

_PDF = re.compile(r"""[^"'\s<>]*SuspensionesProgramadas/[^"'\s<>#?]+\.pdf""", re.IGNORECASE)
_FILENAME_DATE = re.compile(r"(\d{4})_([a-z]+)_(\d{1,2})", re.IGNORECASE)
_TEXT_DATE = re.compile(r"(\d{1,2})\s+de\s+([a-záéíóú]+)\s+de\s+(\d{4})", re.IGNORECASE)


def _date(year: str, month: str, day: str) -> date | None:
    month_number = MONTHS.get(strip_accents(month.lower()))
    if not month_number:
        return None
    try:
        return date(int(year), month_number, int(day))
    except ValueError:
        return None


def _iso(day: date | None) -> str | None:
    return day.isoformat() if day else None


def list_pdfs(html: str, base: str = PAGE) -> list[str]:
    """The URLs of the cut PDFs the page links to, without repeats."""
    return list(dict.fromkeys(urljoin(base, link) for link in _PDF.findall(html)))


def date_from_filename(url: str) -> date | None:
    """'.../2026_julio_08PF.pdf' -> 2026-07-08."""
    found = _FILENAME_DATE.search(url.rsplit("/", 1)[-1])
    if not found:
        return None
    year, month, day = found.groups()
    return _date(year, month, day)


def date_from_text(text: str) -> date | None:
    """'Miércoles 08 de julio de 2026' -> 2026-07-08."""
    found = _TEXT_DATE.search(text)
    if not found:
        return None
    day, month, year = found.groups()
    return _date(year, month, day)


def parse_pdf(content: bytes) -> dict[str, Any]:
    """Reads the table of cuts of a daily PDF."""
    cuts = []
    for table in pdf_tables(content):
        for row in table:
            cells = [clean(c) for c in row]
            if len(cells) < 5 or _is_header(cells) or not any(cells[:2]):
                continue
            feeder, address, start, until, work = cells[:5]
            cuts.append(
                {
                    "alimentador": feeder,
                    "direccion": address,
                    "desde": clock(start),
                    "hasta": clock(until),
                    "trabajo": work,
                }
            )
    return {"fecha": _iso(date_from_text(pdf_text(content))), "cortes": cuts}


def _is_header(cells: list[str]) -> bool:
    return strip_accents(cells[0].lower()).startswith("alimentador")


def poster_candidates(posters_html: str, media: list[dict[str, Any]], today: date) -> list[str]:
    """Recent PDFs that may be timetables of cuts, newest first.

    They are the ones linked from the "Programación de cortes" page and the ones in the media
    library whose title speaks of cuts or maintenance, uploaded in the last RECENT_DAYS days.
    """
    start = today - timedelta(days=RECENT_DAYS)
    upload_dates: dict[str, str] = {}
    for item in media:
        url = item.get("source_url") or ""
        title = (item.get("title") or {}).get("rendered") or ""
        uploaded = (item.get("date") or "")[:10]
        if uploaded >= start.isoformat() and _OUTAGE_WORDS.search(f"{title} {url}"):
            upload_dates.setdefault(url, uploaded)
    for upload in _UPLOAD.finditer(posters_html):
        year, month = int(upload.group(1)), int(upload.group(2))
        if date(year, month, 1) >= start.replace(day=1):
            upload_dates.setdefault(upload.group(0), f"{year:04d}-{month:02d}")
    newest_first = sorted(upload_dates, key=lambda url: upload_dates[url], reverse=True)
    return newest_first[:MAX_POSTERS]


def read_poster(content: bytes) -> dict[str, Any] | None:
    """Date, provinces and whether it mentions Cuenca; None if the PDF is not a timetable."""
    text = pdf_text(content)
    if not (_OUTAGE_WORDS.search(text) and _HOUR_RANGE.search(text)):
        return None
    words = f" {' '.join(re.findall(r'[a-zñ]+', strip_accents(text.lower())))} "
    provinces = [
        province
        for province, cantons in PROVINCES.items()
        if any(f" {canton} " in words for canton in cantons)
    ]
    return {
        "fecha": _iso(date_from_text(text)),
        "provincias": provinces,
        "menciona_cuenca": " cuenca " in words,
    }


class PosterReader:
    """Finds and reads the loose posters of the last days (see the module docstring)."""

    def __init__(self, download: network.Downloader, today: date) -> None:
        self._download = download
        self._today = today

    def read(self) -> list[dict[str, Any]]:
        """The posters, newest first."""
        html = decode(self._download(POSTERS_PAGE))
        media = json.loads(decode(self._download(MEDIA_API)))
        posters = []
        for url in poster_candidates(html, media if isinstance(media, list) else [], self._today):
            try:
                poster = read_poster(self._download(url))
            except urllib.error.HTTPError as error:
                if error.code >= 500:
                    raise
                continue
            if poster:
                posters.append({"pdf": url, **poster})
        posters.sort(key=lambda p: p["fecha"] or "", reverse=True)
        return posters


class PowerCutsSource(Source):
    """Scheduled power cuts, by address."""

    key = "luz"

    def fetch(self) -> SourceResult:
        publications, unavailable = self._daily_publications()
        dates = [p["fecha"] for p in publications if p["fecha"]]
        last_date = dates[-1] if dates else None
        posters, posters_error = self._posters()
        data = {
            "metadata": {
                "titulo": "Suspensiones programadas del servicio eléctrico",
                "fuente": "Centro Sur C.A.",
                "pagina": PAGE,
                "ultima_publicacion": last_date,
                "nota": "Las direcciones son texto tal como lo publica Centro Sur; no traen "
                "coordenadas. Revise ultima_publicacion: la página no siempre se actualiza.",
                "pdfs_no_disponibles": unavailable,
                "programacion": POSTERS_PAGE,
                "otras_publicaciones_error": posters_error,
            },
            "publicaciones": publications,
            "otras_publicaciones": posters,
        }
        return SourceResult(
            files={"luz/suspensiones.json": data},
            summary={
                "publicaciones": len(publications),
                "cortes": sum(len(p["cortes"]) for p in publications),
                "ultima_publicacion": last_date,
                "pdfs_no_disponibles": len(unavailable),
                "otras_publicaciones": len(posters),
                "otras_mencionan_cuenca": sum(p["menciona_cuenca"] for p in posters),
            },
        )

    def _daily_publications(self) -> tuple[list[dict[str, Any]], list[str]]:
        """The daily PDFs, oldest first, and the URLs of the ones that no longer exist."""
        publications = []
        unavailable = []
        for url in list_pdfs(decode(self._download(PAGE))):
            try:
                content = self._download(url)
            except urllib.error.HTTPError as error:
                # The page sometimes links PDFs that no longer exist; note them and go on.
                if error.code >= 500:
                    raise
                unavailable.append(url)
                continue
            publication = parse_pdf(content)
            if publication["fecha"] is None:
                publication["fecha"] = _iso(date_from_filename(url))
            publications.append({"pdf": url, **publication})
        publications.sort(key=lambda p: p["fecha"] or "")
        return publications, unavailable

    def _posters(self) -> tuple[list[dict[str, Any]], str | None]:
        """The loose posters. They are an extra: if they fail, note the error and go on."""
        try:
            return PosterReader(self._download, self._today()).read(), None
        except (urllib.error.URLError, ValueError, RuntimeError) as error:
            return [], f"{type(error).__name__}: {error}"
