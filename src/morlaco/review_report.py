"""Which data is getting old? The bot reviews it every day.

The automatic sources update themselves, but some things nobody sees coming: a line notice
about to expire, the on-duty pharmacies running out before ARCSA publishes the next month,
hand-kept data that nobody has reviewed in months or a source that has been failing for
days. This module lists them, one `Check` each; the workflow puts them in a GitHub notice so
a person acts before the page shows something old.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from morlaco import review_gtfs
from morlaco.common import parse_date
from morlaco.output import STATE_FILE, DataReader
from morlaco.pharmacy_watch import PharmacyWatch
from morlaco.sources import holidays

PHARMACY_DAYS = 7  # warn if the published shifts run out in less than this
NOTICE_DAYS = 14  # warn if a line change or the garbage holidays expire in less than this
HOLIDAY_DAYS = 30  # warn if the list of upcoming days off runs out before this
REVIEW_DAYS = 90  # warn if hand-kept data goes longer than this without a review
SERVICES_DAYS = 5  # warn if a day off is closer than this and does not say what changes
# Sources that change little and sometimes do not answer GitHub's servers: when they fail, the
# page goes on with their last good data, and it is only reported once that data is older than
# these days. (Cuenca en Datos, where the buses come from, could no longer be downloaded from
# GitHub in November 2026 and its data had not changed for months. Movilidad, from
# OpenStreetMap: only the main Overpass server can handle its heavy query, and at times it
# does not answer GitHub; bike lanes and charging points change little from day to day.)
PARTIAL_DAYS = 2  # warn if a part of a source does not come for this long
SOURCE_TOLERANCE_DAYS = {"buses": 21, "movilidad": 7, "lluvia": 2}


@dataclass(frozen=True)
class Finding:
    """One thing that needs attention: what it is about and what to do."""

    topic: str
    message: str


def is_tolerated_failure(name: str, entry: dict[str, Any], today: date) -> bool:
    """Whether a failing source still has good data that is recent enough.

    Both this review and the failure notice of the GitHub job use it, so a source known to be
    down does not turn every run red while its data is still good."""
    tolerance = SOURCE_TOLERANCE_DAYS.get(name, 0)
    last_good = parse_date(entry.get("actualizado"))
    return bool(tolerance and last_good and today - last_good <= timedelta(days=tolerance))


class Check(ABC):
    """Looks for one kind of data that is getting old."""

    def __init__(self, reader: DataReader, today: date) -> None:
        self._reader = reader
        self._today = today

    @abstractmethod
    def find(self) -> Iterator[Finding]:
        """What this check found, if anything."""

    def _is_within(self, day: date, days: int) -> bool:
        """Whether that day has passed or is at most that many days away."""
        return day - self._today <= timedelta(days=days)


class FailingSources(Check):
    """Sources that fail: the page keeps showing their last good data, which may get old."""

    def find(self) -> Iterator[Finding]:
        for name, entry in sorted(self._reader.find_json(STATE_FILE).items()):
            if entry.get("ok") is not False or is_tolerated_failure(name, entry, self._today):
                continue
            # "actualizado" is the last good download (a failure does not change it).
            last_good = parse_date(entry.get("actualizado"))
            age = f" (su último dato bueno es del {last_good.isoformat()})" if last_good else ""
            error = entry.get("error", "error desconocido")
            yield Finding(name, f"La fuente `{name}` falla{age}: {error}")


class IncompleteSources(Check):
    """Sources that came without one of their parts: a press search, the city's map."""

    TOLERANCE_DAYS = {"ide": 21}

    def find(self) -> Iterator[Finding]:
        for name, entry in sorted(self._reader.find_json(STATE_FILE).items()):
            for part, missing in sorted(entry.get("incompleto", {}).items()):
                since = parse_date(missing.get("desde"))
                tolerance = timedelta(days=self.TOLERANCE_DAYS.get(part, PARTIAL_DAYS))
                if since and self._today - since >= tolerance:
                    yield Finding(name, f"{missing.get('motivo')} (desde el {since.isoformat()}).")


class DoubtfulPressNotes(Check):
    """Recent articles that may announce a cut or a closed road and nobody sees: their headline
    is not clear, so a person has to read them."""

    FILES = {
        "agua/avisos.json": "un corte de agua",
        "movilidad/cierres.json": "un cierre de vías",
        "luz/avisos.json": "un corte de luz",
    }
    DAYS = 4

    def find(self) -> Iterator[Finding]:
        discarded = {
            entry.get("enlace")
            for entry in self._reader.find_json("manual/agua.json").get("descartados", [])
        }
        oldest = (self._today - timedelta(days=self.DAYS)).isoformat()
        for path, what in self.FILES.items():
            for note in self._reader.find_json(path).get("dudosos", []):
                if note["publicado"] < oldest or note["enlace"] in discarded:
                    continue
                yield Finding(
                    "prensa",
                    f"¿Anuncia {what}? «{note['titulo']}» ({note['enlace']}). Si es así, "
                    "anótalo en `datos/manual/`; si no, este punto se quita solo en unos días.",
                )


class ReviewReminders(Check):
    """What was done once by hand, or comes from old papers, and nobody remembers to look at."""

    def find(self) -> Iterator[Finding]:
        for entry in self._reader.find_json("manual/revisiones.json").get("revisiones", []):
            reviewed = parse_date(entry.get("revisado"))
            if reviewed and self._today - reviewed > timedelta(days=entry["cada_dias"]):
                yield Finding(
                    "manual",
                    f"{entry['que']}: lo último es del {reviewed.isoformat()}. {entry['como']} "
                    "Después, pon la fecha en `datos/manual/revisiones.json`.",
                )


class DutyPharmaciesEnd(Check):
    """On-duty pharmacies that are running out."""

    def find(self) -> Iterator[Finding]:
        shifts = self._reader.find_json("farmacias/turnos.json").get("turnos", [])
        ends = [day for shift in shifts if (day := parse_date(shift.get("fin")))]
        if not ends:
            yield Finding("farmacias", "No hay turnos de farmacias publicados.")
        elif self._is_within(max(ends), PHARMACY_DAYS):
            yield Finding(
                "farmacias",
                f"Los turnos de farmacias solo llegan hasta el {max(ends).isoformat()}. "
                "Revisa si ARCSA ya publicó el PDF del mes siguiente.",
            )


class PharmacyChanges(Check):
    """Changes in the list of all the pharmacies, until someone reviews them."""

    def find(self) -> Iterator[Finding]:
        for point in PharmacyWatch(self._reader, self._today).pending():
            yield Finding("farmacias", point)


class LineNoticesEnd(Check):
    """Bus line changes about to expire: confirm whether they go on, or let them go."""

    def find(self) -> Iterator[Finding]:
        notices = self._reader.find_json("manual/transporte.json").get("avisos", [])
        # The ones that expire on the same day share one point.
        lines_by_end: dict[date, list[str]] = {}
        for notice in notices:
            end = parse_date(notice.get("hasta"))
            if end and end >= self._today and self._is_within(end, NOTICE_DAYS):
                lines_by_end.setdefault(end, []).extend(notice.get("lineas", []))
        for end, repeated_lines in sorted(lines_by_end.items()):
            lines = list(dict.fromkeys(repeated_lines))
            which = (
                f"de la línea {lines[0]}"
                if len(lines) == 1
                else f"de las líneas {', '.join(lines)}"
            )
            yield Finding(
                "transporte",
                f"El aviso {which} vence el {end.isoformat()}. "
                "Confirma si el cambio sigue y alarga su fecha, o deja que caduque.",
            )


class GarbageHolidaysEnd(Check):
    """The notice about garbage collection on holidays, about to expire."""

    def find(self) -> Iterator[Finding]:
        garbage = self._reader.find_json("manual/basura.json")
        end = parse_date(garbage.get("feriados", {}).get("hasta"))
        if end and self._is_within(end, NOTICE_DAYS):
            yield Finding(
                "basura",
                f"El aviso de feriados de la basura vence el {end.isoformat()}. "
                "Revisa qué dijo EMAC en los últimos feriados y alarga su fecha.",
            )


class HolidayListEnd(Check):
    """The list of upcoming days off, so that it does not run out."""

    def find(self) -> Iterator[Finding]:
        days = self._reader.find_json("manual/feriados.json").get("dias")
        if days is None:
            return
        last = max((d for day in days if (d := parse_date(day.get("fecha")))), default=None)
        if last is None or self._is_within(last, HOLIDAY_DAYS):
            status = f"termina el {last.isoformat()}" if last else "está vacía"
            yield Finding(
                "feriados",
                f"La lista de próximos feriados {status}. "
                "Añade los siguientes días de descanso, con su fuente.",
            )


class HolidayServices(Check):
    """A day off coming up without a note of what the institutions announced (the page shows
    "what changes" from a week before)."""

    def find(self) -> Iterator[Finding]:
        for day in self._reader.find_json("manual/feriados.json").get("dias") or []:
            when = parse_date(day.get("fecha"))
            if not when or when < self._today or not self._is_within(when, SERVICES_DAYS):
                continue
            if "servicios" in day:
                continue
            yield Finding(
                "feriados",
                f"El {when.isoformat()} es día de descanso ({day.get('es')}) y no "
                "está anotado qué cambia. Busca en El Mercurio la nota de servicios en el "
                "feriado y añade a ese día en `datos/manual/feriados.json` `servicios` con "
                "su `lista` (es, en) y su `fuente`; si no hay anuncios, "
                '`"servicios": {"lista": []}`.',
            )


class HolidayNotices(Check):
    """The press announces a day off by decree that is not in the list yet."""

    def find(self) -> Iterator[Finding]:
        notices = self._reader.find_json("feriados/avisos.json")
        holiday_list = self._reader.find_json("manual/feriados.json")
        for notice in holidays.pending(notices, holiday_list):
            yield Finding(
                "feriados",
                f"El Mercurio publicó el {notice['publicado']} «{notice['titulo']}» "
                f"({notice['enlace']}). Si anuncia un día de descanso, añádelo a "
                "`datos/manual/feriados.json` con su fuente; si no, añade el enlace a "
                "`descartados` en ese archivo.",
            )


class GtfsFeed(Check):
    """The GTFS feed that transit apps use.

    `validation` is the folder where the official GTFS validator left its report; without it
    (for example, on one's own computer) the report is not looked at."""

    FEED = "gtfs/cuenca-buses.zip"

    def __init__(self, reader: DataReader, today: date, validation: Path | None) -> None:
        super().__init__(reader, today)
        self._validation = validation

    def find(self) -> Iterator[Finding]:
        for problem in [*self._feed_problems(), *self._validator_notices()]:
            yield Finding("gtfs", f"GTFS: {problem}")

    def _feed_problems(self) -> list[str]:
        feed = self._reader.find_bytes(self.FEED)
        if feed is None:
            return [f"No se ha publicado el feed `datos/{self.FEED}`."]
        return review_gtfs.problems(feed, self._today)

    def _validator_notices(self) -> list[str]:
        if self._validation is None:
            return []
        folder = DataReader(self._validation)
        return review_gtfs.validator_notices(
            folder.find_bytes("report.json"), folder.find_bytes("system_errors.json")
        )


class ManualDataAge(Check):
    """Hand-kept data that nobody has reviewed for a long time."""

    FILES = {
        "transporte.json": "el pasaje y los cambios de líneas",
        "basura.json": "los feriados y dónde llevar cada cosa",
        "feriados.json": "los próximos días de descanso",
        "lugares.json": "los lugares conocidos",
        "tramites.json": "los enlaces de trámites",
        "hospitales.json": "los teléfonos de los hospitales",
    }

    def find(self) -> Iterator[Finding]:
        for file, what in self.FILES.items():
            metadata = self._reader.find_json(f"manual/{file}").get("metadata", {})
            reviewed = parse_date(metadata.get("revisado"))
            if reviewed and self._today - reviewed > timedelta(days=REVIEW_DAYS):
                yield Finding(
                    "manual",
                    f"`datos/manual/{file}` no se revisa desde el {reviewed.isoformat()}: "
                    f"comprueba {what} y actualiza `metadata.revisado`.",
                )


class DataReviewer:
    """Runs all the checks, from the most to the least urgent."""

    def __init__(self, reader: DataReader, today: date, validation: Path | None = None) -> None:
        # A new check is a new class and one more line here.
        self._checks: Sequence[Check] = (
            FailingSources(reader, today),
            IncompleteSources(reader, today),
            DoubtfulPressNotes(reader, today),
            DutyPharmaciesEnd(reader, today),
            PharmacyChanges(reader, today),
            LineNoticesEnd(reader, today),
            GarbageHolidaysEnd(reader, today),
            HolidayListEnd(reader, today),
            HolidayServices(reader, today),
            HolidayNotices(reader, today),
            GtfsFeed(reader, today, validation),
            ManualDataAge(reader, today),
            ReviewReminders(reader, today),
        )

    def review(self) -> list[Finding]:
        return [finding for check in self._checks for finding in check.find()]


def report(findings: Sequence[Finding], today: date) -> str:
    """The body of the GitHub notice: a task list (empty when there is nothing to do)."""
    if not findings:
        return ""
    lines = [f"Revisión automática del {today.isoformat()}. Esto necesita atención:", ""]
    lines += [f"- [ ] {finding.message}" for finding in findings]
    lines += ["", "Este aviso se actualiza cada día y se cierra solo cuando todo está al día."]
    return "\n".join(lines) + "\n"
