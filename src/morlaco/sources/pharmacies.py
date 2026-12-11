"""On-duty pharmacies in Cuenca, from ARCSA's monthly PDFs.

ARCSA (the health control agency) publishes every month one PDF per province with a table per
canton: pharmacy, city, address, phone and the week on duty (from 06:00 to 06:00). The table has
merged cells (dates appear only on the first pharmacy of each week), texts split over several
rows and errors of its own: mistyped years and pharmacies from other cantons listed as Cuenca's.
Here each pharmacy is rebuilt, obvious years are corrected and addresses that name another canton
are discarded.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Any
from urllib.parse import urljoin

from morlaco.common import MONTHS, SourceResult, clean, decode, proper_name, strip_accents
from morlaco.sources.base import Source
from morlaco.sources.pdf import pdf_tables

PAGE = "https://www.controlsanitario.gob.ec/turnos-de-farmacias/"
CITY = "CUENCA"
_PDF = re.compile(
    r"""[^"'\s<>]*Turno-de-farmacia-AZUAY-([A-Za-z]+)-(\d{4})[^"'\s<>]*\.pdf""", re.IGNORECASE
)
_DATE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
_PHONE = re.compile(r"^\d{6,10}$")
# With its prefix: a digit short ("098756092") it cannot be dialled.
_LANDLINE = re.compile(r"^0[2-7]\d{7}$")
_MOBILE = re.compile(r"^09\d{8}$")
_OTHER_CANTON = re.compile(r"\bCANT[OÓ]N\s+(?!CUENCA\b)\w", re.IGNORECASE)
_HEADER = {
    "FARMACIA",
    "CIUDAD",
    "DIRECCION",
    "DIRECCIÓN",
    "TELEFONO",
    "TELÉFONO",
    "FECHA",
    "INICIO",
    "FINAL",
    "06:00 AM",
}
_AZUAY_CANTONS = {
    "CUENCA", "GIRON", "GUALACEO", "NABON", "PAUTE", "PUCARA", "SAN FERNANDO", "SANTA ISABEL",
    "SIGSIG", "ONA", "CHORDELEG", "EL PAN", "SEVILLA DE ORO", "GUACHAPALA",
    "CAMILO PONCE ENRIQUEZ",
}  # fmt: skip

#: Year, month and day as written in the table, which may not be a real date.
WrittenDate = tuple[int, int, int]
Week = tuple[date, date]


def list_pdfs(html: str, base: str = PAGE) -> list[tuple[int, int, str]]:
    """(year, month, url) of the Azuay PDFs the page links to, oldest first."""
    pdfs: dict[str, tuple[int, int, str]] = {}
    for link in _PDF.finditer(html):
        month = MONTHS.get(strip_accents(link.group(1).lower()))
        if month:
            url = urljoin(base, link.group(0))
            pdfs.setdefault(url, (int(link.group(2)), month, url))
    return sorted(pdfs.values())


def fix_week(
    begin: WrittenDate, end: WrittenDate, expected_year: int, pdf_month: int | None = None
) -> Week | None:
    """Corrects mistyped years ('14/11/2023' in a 2026 PDF) using the year and month of the PDF:
    a week that goes from December to January changes year. In January's PDF that week began the
    year before; in December's it begins in the year of the PDF."""
    (_, start_month, start_day), (_, end_month, end_day) = begin, end
    crosses_year = start_month == 12 and end_month == 1
    from_previous_year = crosses_year and (pdf_month is None or pdf_month <= 6)
    start_year = expected_year - (1 if from_previous_year else 0)
    end_year = start_year + (1 if end_month < start_month else 0)
    try:
        week = date(start_year, start_month, start_day), date(end_year, end_month, end_day)
    except ValueError:
        return None
    if not 0 < (week[1] - week[0]).days <= 10:
        return None
    return week


def dialable_phone(text: str) -> str | None:
    """The number in international format for a tel: link, or None if it is no good."""
    digits = re.sub(r"\D", "", text or "")
    if not digits or set(digits) == {"0"} or len(digits) < 7:
        return None
    if len(set(digits)) == 1:  # "1111111" is filler
        return None
    if len(digits) == 7:  # Azuay landline without prefix
        return f"+5937{digits}"
    if _LANDLINE.match(digits) or _MOBILE.match(digits):
        return f"+593{digits[1:]}"
    if len(digits) == 9 and digits.startswith("9"):  # mobile without the 0
        return f"+593{digits}"
    if len(digits) == 8 and digits[0] in "234567":  # landline with the prefix without 0
        return f"+593{digits}"
    return None


_TAGS = re.compile(
    r"\b(CALLE|BARRIO|CARRETERO|KIL[OÓ]METRO|MANZANA|CONJUNTO|BLOQUE|EDIFICIO|PISO|LOCAL|AV\.?ENIDA|"
    r"INTERSECCI[OÓ]N)\s*:\s*",
    re.IGNORECASE,
)
# "NA" (not applicable) is ARCSA's filler for empty fields: "NA LARGA NA NA NA 10-81".
_NO_DATA = re.compile(r"\b(S/N|S/I|SIN INTERSECCI[OÓ]N)\b|(?<!\w)(SN|N/?A)(?!\w)", re.IGNORECASE)
# "6-72", or the number of the shop: "L-4".
_HOUSE_NUMBER = re.compile(r"^(.*?\D)\s+(\d+\s*-\s*\d+|L[ -]?\d+)\s+(.+)$")
# The "S/N" takes the place of the house number.
_WITHOUT_NUMBER = re.compile(r"^(.*?\w)\s+(?:S/N|SN)(?=\s|$)(.*)$")
# "VIA A SAN BARTOLOME BELLA UNION VIA A SAN BARTOLOME": the road, the neighbourhood and again
# the road.
_REPEATED_ROAD = re.compile(r"^(\w+(?: \w+)+?) (.+) \1$")
_EMPTY_BUILDING = re.compile(r"\bEDIFICIO\s*:\s*EDIFICIO\b", re.IGNORECASE)
_ADDRESS_TYPOS = (
    (re.compile(r"\bMARISCAR\b"), "MARISCAL"),
    (re.compile(r"\bENTREDA\b"), "ENTRADA"),
    (re.compile(r"\bESQUIN$"), "ESQUINA"),
)


def readable_address(text: str) -> str:
    """'CALLE: VEGA MUÑOZ 6-72 BORRERO' -> 'Vega Muñoz 6-72 y Borrero'.

    Removes the labels of ARCSA's system ("CALLE:", "BARRIO:"), the "S/N" and the "NA"; if there
    is a Cuenca-style house number (or "S/N" in its place), what follows is the crossing street.
    When ARCSA does not say which one, the street stays alone.
    """
    cleaned = clean(_EMPTY_BUILDING.sub(" ", text or ""))
    cleaned = clean(_TAGS.sub(" ", cleaned))
    cleaned = re.sub(r"\b(CIUDADELA)\s*:", r"\1", cleaned, flags=re.IGNORECASE)
    for typo, fixed in _ADDRESS_TYPOS:
        cleaned = typo.sub(fixed, cleaned)
    cleaned = re.sub(r"\bAV\.(?=\w)", "AV. ", cleaned, flags=re.IGNORECASE)
    if found := _WITHOUT_NUMBER.match(cleaned):
        street, crossing = (clean(_NO_DATA.sub(" ", part)) for part in found.groups())
        street = _REPEATED_ROAD.sub(r"\1 \2", street)
        # "S/N CALLE SN": the source did not say which one.
        if crossing.upper() in {"CALLE", "AV", "AV.", "AVENIDA"}:
            crossing = ""
        cleaned = " y ".join(filter(None, [street, crossing]))
    cleaned = clean(_NO_DATA.sub(" ", cleaned))
    house = _HOUSE_NUMBER.match(cleaned)
    if house and " y " not in cleaned:
        street, number, crossing = house.groups()
        cleaned = f"{street} {number.replace(' ', '')} y {crossing}"
    return proper_name(cleaned)


# "MCU01" and "MRIC2" are branch codes; "N:", and "NÑ" (a badly exported "N°"), the number.
_BRANCH_CODE = re.compile(
    r"\b(?:[A-Za-z]{2,4}\d{2,}|M[A-Z]{2,3}\d|CUE)(?=\s|$)|\bN[Ñº°:]\s*(?=\d)", re.IGNORECASE
)


def pharmacy_name(text: str) -> str:
    """'FARMACIAS MIA MCU01' -> 'Farmacias Mia'; removes internal branch codes and typos."""
    cleaned = _BRANCH_CODE.sub(" ", text or "")
    cleaned = re.sub(r"\bFARMCIA\b", "FARMACIA", cleaned, flags=re.IGNORECASE)
    return proper_name(cleaned)


@dataclass
class ListedPharmacy:
    """A pharmacy of the table, as ARCSA writes it."""

    city: str
    name: str
    address: str
    phone: str
    week: Week | None


class _PharmacyRows:
    """The rows of one pharmacy: the one that has the city and the ones that continue it."""

    def __init__(self, cells: list[str], city_column: int, week: Week | None) -> None:
        phone_column = next(
            (i for i, c in enumerate(cells) if i > city_column and _PHONE.match(c)), None
        )
        self._city_column = city_column
        self._address_end = phone_column if phone_column is not None else len(cells)
        self._city = cells[city_column]
        self._phone = cells[phone_column] if phone_column is not None else ""
        self._week = week
        self._name = cells[:city_column]
        self._address = _without_dates(cells[city_column + 1 : self._address_end])

    def add(self, cells: list[str]) -> None:
        """Completes the name and the address with a row that continues the pharmacy."""
        self._name += _without_dates(cells[: self._city_column])
        self._address += _without_dates(cells[self._city_column : self._address_end])

    def pharmacy(self) -> ListedPharmacy:
        return ListedPharmacy(
            city=self._city,
            name=clean(" ".join(self._name)),
            address=clean(" ".join(self._address)),
            phone=self._phone,
            week=self._week,
        )


class DutyTableReader:
    """Rebuilds the pharmacies from the rows of a PDF's tables.

    A pharmacy begins on the row that has the city; the following rows without a city complete
    its name or its address, depending on the column. Dates are inherited from the last pharmacy
    that had them (merged cells). The reader remembers the city and the week between pages.
    """

    def __init__(self, year: int, month: int | None = None) -> None:
        self._year = year
        self._month = month
        self._city: str | None = None
        self._week: Week | None = None

    def read(self, rows: list[list[Any]]) -> list[ListedPharmacy]:
        """The pharmacies of one table."""
        pharmacies: list[_PharmacyRows] = []
        for row in rows:
            cells = [clean(c) for c in row]
            if not any(cells) or _is_header(cells):
                continue
            city_column = _city_column(cells)
            if city_column is not None:
                self._update_week(cells, cells[city_column])
                pharmacies.append(_PharmacyRows(cells, city_column, self._week))
            elif pharmacies:
                pharmacies[-1].add(cells)
        return [p.pharmacy() for p in pharmacies]

    def _update_week(self, cells: list[str], city: str) -> None:
        if city != self._city:
            self._city, self._week = city, None
        dates = [written for c in cells if (written := _written_date(c))]
        if len(dates) >= 2:
            self._week = fix_week(dates[0], dates[1], self._year, self._month)


def _written_date(text: str) -> WrittenDate | None:
    found = _DATE.match(text)
    if not found:
        return None
    day, month, year = (int(x) for x in found.groups())
    return year, month, day


def _without_dates(cells: list[str]) -> list[str]:
    return [c for c in cells if not _written_date(c)]


def _is_header(cells: list[str]) -> bool:
    filled = [c.upper() for c in cells if c]
    return bool(filled) and all(c in _HEADER for c in filled)


def _city_column(cells: list[str]) -> int | None:
    """The column that has a city, after the pharmacy's name. Without a name before it, it is
    the end of an address ("AV. / CUENCA"), not another pharmacy."""
    return next(
        (i for i, c in enumerate(cells) if any(cells[:i]) and c.isupper() and _is_canton(c)),
        None,
    )


def _is_canton(text: str) -> bool:
    return strip_accents(text).upper() in _AZUAY_CANTONS


def parse_pdf(content: bytes, year: int, month: int | None = None) -> list[ListedPharmacy]:
    """Every pharmacy of the PDF (of all cantons), with its week on duty."""
    reader = DutyTableReader(year, month)
    return [pharmacy for table in pdf_tables(content) for pharmacy in reader.read(table)]


def _phones_with_prefix(pharmacies: list[ListedPharmacy]) -> dict[str, str]:
    """'2993100' -> '022993100', when the table itself writes it with one prefix elsewhere.

    The chains list a Quito number, sometimes without the "02": dialled as Cuenca's, it would
    ring somebody else."""
    prefixed: dict[str, set[str]] = {}
    for listed in pharmacies:
        if _LANDLINE.match(listed.phone):
            prefixed.setdefault(listed.phone[2:], set()).add(listed.phone)
    return {short: min(full) for short, full in prefixed.items() if len(full) == 1}


def group_cuenca(pharmacies: list[ListedPharmacy]) -> tuple[list[dict[str, Any]], int]:
    """Cuenca's pharmacies grouped by week, and how many were discarded."""
    weeks: dict[Week, list[dict[str, Any]]] = {}
    discarded = 0
    full_phones = _phones_with_prefix(pharmacies)
    for listed in pharmacies:
        if strip_accents(listed.city).upper() != CITY:
            continue
        if not listed.week or not listed.name or _OTHER_CANTON.search(listed.address):
            discarded += 1
            continue
        on_duty = weeks.setdefault(listed.week, [])
        phone = full_phones.get(listed.phone, listed.phone)
        tel = dialable_phone(phone)
        pharmacy = {
            "nombre": pharmacy_name(listed.name),
            "direccion": readable_address(listed.address),
            "telefono": phone if tel else None,
            "tel": tel,
        }
        same = (pharmacy["nombre"], pharmacy["direccion"])
        if all((other["nombre"], other["direccion"]) != same for other in on_duty):
            on_duty.append(pharmacy)
    duties = [
        {"inicio": begin.isoformat(), "fin": end.isoformat(), "farmacias": on_duty}
        for (begin, end), on_duty in sorted(weeks.items())
    ]
    return duties, discarded


class DutyPharmaciesSource(Source):
    """Cuenca's pharmacies on duty, week by week."""

    key = "farmacias"

    def fetch(self) -> SourceResult:
        pdfs = list_pdfs(decode(self._download(PAGE)))
        if not pdfs:
            raise ValueError("ARCSA no enlaza ningún PDF de turnos de Azuay")
        # The PDF of the latest month and the one before it.
        used = pdfs[-2:]
        pharmacies: list[ListedPharmacy] = []
        for year, month, url in used:
            pharmacies += parse_pdf(self._download(url), year, month)
        duties, discarded = group_cuenca(pharmacies)
        data = {
            "metadata": {
                "titulo": "Farmacias de turno de Cuenca",
                "fuente": "ARCSA, Coordinación Zonal 6",
                "pagina": PAGE,
                "pdfs": [url for *_, url in used],
                "horario": "Cada turno va de las 06:00 del día de inicio a las 06:00 del día "
                "final.",
                "descartadas": discarded,
                "nota": "Datos tal como los publica ARCSA, que pueden tener errores. Se descartan "
                "las farmacias cuya dirección nombra otro cantón y se corrigen los años mal "
                "escritos. Llama antes de ir.",
            },
            "turnos": duties,
        }
        return SourceResult(
            files={"farmacias/turnos.json": data},
            summary={
                "semanas": len(duties),
                "farmacias": sum(len(d["farmacias"]) for d in duties),
                "descartadas": discarded,
            },
        )
