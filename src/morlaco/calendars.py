"""Calendars in iCalendar format (RFC 5545): garbage collection by zone, water cuts and days off.

People can subscribe to each .ics file from Google Calendar, the iPhone calendar or
Outlook. The subscription is read again every so often, so when EMAC changes its schedule,
everyone's calendar updates itself.

Each zone has two weekly events: the black bag days and the day when the light-blue bag
(recyclables) goes out too. The content does not depend on the date it is generated on, so a
file only changes when its data does.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from morlaco.common import DAY_NAME

PAGE = "https://nezusas.github.io/morlaco/web/"
TIME_ZONE = "America/Guayaquil"
# Reference Monday for the first occurrence of each event.
FIRST_MONDAY = date(2026, 1, 5)
# Fixed, so the file does not change on every run.
STAMP = "20260101T000000Z"
ICAL_DAYS = {1: "MO", 2: "TU", 3: "WE", 4: "TH", 5: "FR", 6: "SA", 7: "SU"}
ALERT_MINUTES = 60

_ICAL_TIME_ZONE = [
    "BEGIN:VTIMEZONE",
    f"TZID:{TIME_ZONE}",
    "BEGIN:STANDARD",
    "DTSTART:19700101T000000",
    "TZOFFSETFROM:-0500",
    "TZOFFSETTO:-0500",
    "TZNAME:-05",
    "END:STANDARD",
    "END:VTIMEZONE",
]


def escape(text: str) -> str:
    """Escape an iCalendar text value."""
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def fold(line: str, maximum: int = 75) -> list[str]:
    """Split a line into chunks of at most 75 bytes, without cutting UTF-8 characters."""
    chunks: list[str] = []
    current = ""
    limit = maximum
    for character in line:
        if len((current + character).encode("utf-8")) > limit:
            chunks.append(current)
            current = character
            limit = maximum - 1  # the continuations start with a space
        else:
            current += character
    chunks.append(current)
    return [chunks[0], *(" " + chunk for chunk in chunks[1:])]


@dataclass
class Calendar:
    """A subscribable calendar, as the lines of its .ics file."""

    name: str
    description: str
    product: str
    refresh: str  # how often the apps read it again, as an iCalendar duration
    # Calendar colour: Apple and the apps that follow RFC 7986 respect it.
    # Google Calendar ignores it and lets each person pick their own.
    color: str
    apple_color: str | None = None
    has_times: bool = True  # whether any event has a time of day, which needs the time zone
    events: list[list[str]] = field(default_factory=list)

    def to_ics(self) -> str:
        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            f"PRODID:-//Morlaco//{self.product}//ES",
            "CALSCALE:GREGORIAN",
            "METHOD:PUBLISH",
            f"X-WR-CALNAME:{escape(self.name)}",
            f"X-WR-CALDESC:{escape(self.description)}",
            f"X-WR-TIMEZONE:{TIME_ZONE}",
            f"REFRESH-INTERVAL;VALUE=DURATION:{self.refresh}",
            f"X-PUBLISHED-TTL:{self.refresh}",
            f"COLOR:{self.color}",
        ]
        if self.apple_color:
            lines.append(f"X-APPLE-CALENDAR-COLOR:{self.apple_color}")
        if self.has_times:
            lines += _ICAL_TIME_ZONE
        for event in self.events:
            lines += ["BEGIN:VEVENT", *event, "END:VEVENT"]
        lines.append("END:VCALENDAR")
        folded = [chunk for line in lines for chunk in fold(line)]
        return "\r\n".join(folded) + "\r\n"


def _datetime(day: date, hhmm: str) -> str:
    hours, minutes = (int(x) for x in hhmm.split(":"))
    # "24:00" is the midnight of the next day.
    day += timedelta(days=hours // 24)
    return f"{day:%Y%m%d}T{hours % 24:02d}{minutes:02d}00"


def _time_span(day: date, start: str, until: str) -> list[str]:
    """An event with a time of day."""
    return [
        f"DTSTART;TZID={TIME_ZONE}:{_datetime(day, start)}",
        f"DTEND;TZID={TIME_ZONE}:{_datetime(day, until)}",
    ]


def _whole_day(day: date) -> list[str]:
    return [
        f"DTSTART;VALUE=DATE:{day:%Y%m%d}",
        f"DTEND;VALUE=DATE:{day + timedelta(days=1):%Y%m%d}",
    ]


def _alarm(trigger: str, text: str) -> list[str]:
    return [
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        f"TRIGGER:-{trigger}",
        f"DESCRIPTION:{escape(text)}",
        "END:VALARM",
    ]


def _join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} y {names[-1]}"


# ---------- Garbage collection ----------


def file_name(zone: int) -> str:
    return f"recoleccion/calendarios/zona-{zone}.ics"


def _collection_event(zone: dict[str, Any], days: list[int], recycling: int | None) -> list[str]:
    """A weekly event. When the recycling day is one of its days, it is the light-blue bag's."""
    number = zone["zona"]
    first_day = FIRST_MONDAY + timedelta(days=min(days) - 1)
    start, until = zone["desde"], zone["hasta"]
    until_text = "la medianoche" if until == "24:00" else f"las {until}"

    if recycling in days:
        key = "reciclaje"
        title = "♻️ Recolección: bolsa negra y celeste"
        what_to_drop = "Saque la bolsa negra y la bolsa celeste (reciclables)"
        bag_lines = [
            f"🖤💙 Hoy saque la bolsa negra y la bolsa celeste (reciclables) antes de las {start}."
        ]
        color = "skyblue"
    else:
        key = "basura"
        title = "🗑️ Recolección: bolsa negra"
        what_to_drop = "Saque la bolsa negra"
        bag_lines = [f"🖤 Saque la bolsa negra antes de las {start}."]
        if recycling:
            bag_lines.append(f"💙 La bolsa celeste (reciclables) va el {DAY_NAME[recycling]}.")
        color = "royalblue"

    description = "\n".join(
        [
            f"🕐 El camión de la basura pasa entre las {start} y {until_text}.",
            *bag_lines,
            f"📍 Zona {number} de EMAC: {_join(zone['dias'])}.",
            "",
            "🏛️ Cuenca es Patrimonio Cultural de la Humanidad: ayudemos a mantenerla limpia.",
            f"Conozca la app Cuenca Hoy: {PAGE}",
            "Datos de EMAC EP. Morlaco no es un servicio oficial.",
        ]
    )
    return [
        f"UID:morlaco-zona-{number}-{key}@nezusas.github.io",
        f"DTSTAMP:{STAMP}",
        *_time_span(first_day, start, until),
        f"RRULE:FREQ=WEEKLY;BYDAY={','.join(ICAL_DAYS[d] for d in sorted(days))}",
        f"SUMMARY:{escape(title)}",
        f"DESCRIPTION:{escape(description)}",
        f"LOCATION:{escape(f'Zona {number} de recolección, Cuenca, Ecuador')}",
        f"URL:{PAGE}",
        f"COLOR:{color}",
        "TRANSP:TRANSPARENT",
        *_alarm(f"PT{ALERT_MINUTES}M", f"{what_to_drop}: el camión pasa desde las {start}."),
    ]


def zone_calendar(zone: dict[str, Any]) -> str:
    """The .ics file of a zone, from its properties in zonas.geojson."""
    days = list(zone["dias_iso"])
    recycling = (
        days[zone["dias"].index(zone["dia_reciclaje"])] if zone.get("dia_reciclaje") else None
    )
    black_bag_days = [day for day in days if day != recycling]
    calendar = Calendar(
        name=f"♻️ Cuenca limpia (zona {zone['zona']})",
        # No commas: some apps show the escaped comma of these X-WR fields as is.
        description="Días y horas en que pasa el camión de la basura de EMAC EP por su zona de "
        "Cuenca. Publicado por Morlaco.",
        product="Recoleccion de basura de Cuenca",
        refresh="P1D",
        color="royalblue",
        apple_color="#2D63A8",
    )
    if black_bag_days:
        calendar.events.append(_collection_event(zone, black_bag_days, recycling))
    if recycling:
        calendar.events.append(_collection_event(zone, [recycling], recycling))
    return calendar.to_ics()


# ---------- Water cuts ----------

WATER_FILE = "agua/cortes.ics"
# The reminder comes the evening before: there is time to fill a bucket.
WATER_ALERT_HOURS = 12


def _water_event(outage: dict[str, Any], uid: str) -> list[str]:
    day = date.fromisoformat(outage["fecha"])
    text = outage.get("es", {})
    start, until = outage.get("desde"), outage.get("hasta")
    source = outage.get("fuente", {})
    if start and until:
        when = _time_span(day, start, until)
        schedule = f"🕐 De {start} a {until}."
    else:  # no published hours: the whole day
        when = _whole_day(day)
        schedule = "🕐 Sin horario publicado."
    details = [
        schedule,
        f"📍 Sectores: {text['sectores']}." if text.get("sectores") else "",
        f"🔧 {text['motivo']}." if text.get("motivo") else "",
    ]
    origin = [
        f"Fuente: {source['nombre']}. {source.get('url', '')}".strip() if source else "",
        "ETAPA EP anuncia sus cortes en redes sociales y en su línea 188; Morlaco los toma "
        "de la prensa, así que puede haber cortes que no estén aquí.",
        f"Conozca la app Cuenca Hoy: {PAGE}",
    ]
    description = "\n".join([*filter(None, details), "", *filter(None, origin)])
    return [
        f"UID:{uid}@nezusas.github.io",
        f"DTSTAMP:{STAMP}",
        *when,
        "SUMMARY:💧 Corte de agua en Cuenca",
        f"DESCRIPTION:{escape(description)}",
        f"LOCATION:{escape(text.get('sectores') or 'Cuenca, Ecuador')}",
        f"URL:{PAGE}?ver=cortes",
        "TRANSP:TRANSPARENT",
        *_alarm(
            f"PT{WATER_ALERT_HOURS}H",
            "Corte de agua programado en Cuenca: revise si es en su sector.",
        ),
    ]


def water_calendar(water: dict[str, Any]) -> str:
    """The .ics of the confirmed water cuts (datos/manual/agua.json), one per event.

    Like the garbage one, it is a subscription: a new cut shows up by itself in everyone's
    calendar, with a reminder the evening before. With no cuts it is an empty calendar, which
    is still valid."""
    calendar = Calendar(
        name="💧 Cortes de agua (Cuenca)",
        description="Cortes de agua programados en Cuenca que la prensa publica citando a "
        "ETAPA EP. Publicado por Morlaco.",
        product="Cortes de agua de Cuenca",
        refresh="PT6H",
        color="steelblue",
        apple_color="#2F7FB8",
    )
    seen: dict[str, int] = {}
    for outage in sorted(water.get("cortes", []), key=lambda c: (c["fecha"], c.get("desde") or "")):
        base = f"morlaco-agua-{outage['fecha']}-{(outage.get('desde') or 'dia').replace(':', '')}"
        seen[base] = seen.get(base, 0) + 1
        uid = base if seen[base] == 1 else f"{base}-{seen[base]}"
        calendar.events.append(_water_event(outage, uid))
    return calendar.to_ics()


# ---------- Days off ----------

HOLIDAYS_FILE = "feriados/feriados.ics"


def _holiday_event(day: dict[str, Any]) -> list[str]:
    source = day.get("fuente", {})
    origin = f"Fuente: {source.get('nombre', '')} {source.get('url', '')}".strip()
    description = [*([origin] if source else []), f"Conozca la app Cuenca Hoy: {PAGE}"]
    name = day["es"]
    return [
        f"UID:morlaco-feriado-{day['fecha']}@nezusas.github.io",
        f"DTSTAMP:{STAMP}",
        *_whole_day(date.fromisoformat(day["fecha"])),
        f"SUMMARY:{escape('📅 ' + name[:1].upper() + name[1:])}",
        "DESCRIPTION:" + escape("\n".join(description)),
        "TRANSP:TRANSPARENT",
    ]


def holiday_calendar(holidays: dict[str, Any]) -> str:
    """The .ics of the days off (datos/manual/feriados.json): an all-day event for each date,
    with its source. For subscribers, the ones noted down later show up by themselves."""
    calendar = Calendar(
        name="📅 Feriados (Cuenca)",
        description="Días de descanso en Cuenca: feriados nacionales con su traslado, el "
        "feriado local y las suspensiones de jornada. Publicado por Morlaco.",
        product="Feriados de Cuenca",
        refresh="P1D",
        color="seagreen",
        has_times=False,
    )
    for day in sorted(holidays.get("dias", []), key=lambda d: d["fecha"]):
        calendar.events.append(_holiday_event(day))
    return calendar.to_ics()
