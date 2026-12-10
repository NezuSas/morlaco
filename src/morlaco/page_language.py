"""The language of the pages for search engines: their texts and how dates and lists read."""

from __future__ import annotations

from datetime import date
from typing import Any

DAYS_EN = {
    "lunes": "Monday", "martes": "Tuesday", "miércoles": "Wednesday", "jueves": "Thursday",
    "viernes": "Friday", "sábado": "Saturday", "domingo": "Sunday",
}  # fmt: skip
DAYS_ES = list(DAYS_EN)
MONTHS_ES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
             "septiembre", "octubre", "noviembre", "diciembre"]  # fmt: skip
MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August",
             "September", "October", "November", "December"]  # fmt: skip

TEXTS = {
    "es": {
        "meet_app": "Conozca la app Cuenca Hoy",
        "other_language": "English",
        "and": "y",
        "midnight": "medianoche",
        "zone_title": "Horario de la basura en la zona {zone} de Cuenca",
        "zone_description": "El camión de la basura de EMAC pasa por la zona {zone} de Cuenca {days}, de {start} a {until}. La bolsa celeste va el {recycling}.",
        "zone_schedule": "El camión de la basura pasa {days}, de {start} a {until}.",
        "zone_recycling": "La bolsa celeste, con reciclables, va solo el {recycling}.",
        "zone_bags": "Bolsa negra: restos de comida y todo lo que no se recicla. Bolsa celeste: papel, cartón, plásticos, latas y tetrapak, limpios y secos.",
        "zone_put_out": "Saque las bolsas antes de que empiece el horario.",
        "zone_calendar": "Reciba un aviso antes de cada recolección: suscríbase al calendario de la zona {zone}.",
        "zone_find": "¿No sabe en qué zona está? La app Cuenca Hoy se lo dice con su calle, junto con los cortes de agua y luz, las farmacias de turno y los buses que pasan cerca.",
        "other_zones": "Otras zonas",
        "zone_question": "¿A qué hora pasa la basura en la zona {zone} de Cuenca?",
        "pharmacies_title": "Farmacias de turno en Cuenca",
        "pharmacies_description": "Las farmacias de turno de Cuenca, abiertas las 24 horas, con dirección y teléfono. Según el calendario de ARCSA.",
        "pharmacies_shift": "Del {begin} al {end} a las 06:00",
        "pharmacies_none": "ARCSA todavía no ha publicado el turno de esta semana.",
        "pharmacies_next_week": "La semana siguiente",
        "pharmacies_note": "Datos de ARCSA, que pueden tener errores: llame antes de ir. En la app Cuenca Hoy aparecen ordenadas por cercanía a su calle.",
        "water_title": "Cortes de agua en Cuenca",
        "water_description": "Cortes de agua anunciados por ETAPA EP en Cuenca, con sus sectores y horario.",
        "water_none": "No hay cortes de agua anunciados para los próximos días.",
        "water_note": "ETAPA EP anuncia sus cortes en redes sociales y en su línea 188; Morlaco los toma de la prensa que cita a ETAPA, así que puede haber cortes que no estén aquí.",
        "water_cut": "{day}, de {start} a {until}",
        "water_unconfirmed": "Posibles cortes, por confirmar",
        "water_unconfirmed_note": "Morlaco los tomó de la prensa automáticamente y nadie los ha revisado todavía: lea la nota antes de fiarse.",
        "water_published": "Publicado el {day}",
        "water_read": "Leer la nota en El Mercurio",
        "source": "Fuente",
        "index_title": "Servicios de Cuenca, hoy",
        "index_description": "Horario de la basura por zona, farmacias de turno y cortes de agua en Cuenca, Ecuador.",
        "index_garbage": "Horario de la basura por zona",
        "footer": "Morlaco no es un servicio oficial. Datos de EMAC EP, ARCSA, ETAPA EP y el portal Cuenca en Datos. Hecho en Cuenca por Nezu S.A.S.",
    },
    "en": {
        "meet_app": "Meet the Cuenca Hoy app",
        "other_language": "Español",
        "and": "and",
        "midnight": "midnight",
        "zone_title": "Garbage collection schedule in zone {zone}, Cuenca",
        "zone_description": "EMAC's garbage truck comes by zone {zone} of Cuenca on {days}, {start} to {until}. The light-blue recycling bag goes out on {recycling}.",
        "zone_schedule": "The truck comes by on {days}, {start} to {until}.",
        "zone_recycling": "The light-blue bag, with recyclables, only goes out on {recycling}.",
        "zone_bags": "Black bag: food scraps and anything that isn’t recycled. Light-blue bag: paper, cardboard, plastics, cans and Tetra Pak, clean and dry.",
        "zone_put_out": "Put the bags out before the collection window starts.",
        "zone_calendar": "Get a reminder before every collection: subscribe to the zone {zone} calendar.",
        "zone_find": "Not sure which zone you’re in? The Cuenca Hoy app tells you from your street, along with water and power cuts, on-duty pharmacies and the buses nearby.",
        "other_zones": "Other zones",
        "zone_question": "What time is garbage collected in zone {zone} of Cuenca?",
        "pharmacies_title": "On-duty pharmacies in Cuenca",
        "pharmacies_description": "Cuenca's on-duty pharmacies, open 24 hours, with address and phone. From ARCSA's schedule.",
        "pharmacies_shift": "From {begin} to {end} at 06:00",
        "pharmacies_none": "ARCSA hasn’t published this week’s schedule yet.",
        "pharmacies_next_week": "The following week",
        "pharmacies_note": "ARCSA data, which may contain errors: call before you go. In Morlaco they’re sorted by distance from your street.",
        "water_title": "Water cuts in Cuenca",
        "water_description": "Water cuts announced by ETAPA EP in Cuenca, with their sectors and hours.",
        "water_none": "No water cuts announced for the coming days.",
        "water_note": "ETAPA EP announces its cuts on social media and on its 188 line; Morlaco takes them from press articles that quote ETAPA, so there may be cuts that aren’t listed here.",
        "water_cut": "{day}, {start} to {until}",
        "water_unconfirmed": "Possible cuts, to be confirmed",
        "water_unconfirmed_note": "Morlaco picked these up from the press automatically and nobody has reviewed them yet: read the article before relying on them.",
        "water_published": "Published {day}",
        "water_read": "Read the article in El Mercurio (in Spanish)",
        "source": "Source",
        "index_title": "Cuenca services today",
        "index_description": "Garbage schedule by zone, on-duty pharmacies and water cuts in Cuenca, Ecuador.",
        "index_garbage": "Garbage schedule by zone",
        "footer": "Morlaco is not an official service. Data from EMAC EP, ARCSA, ETAPA EP and the Cuenca en Datos portal. Made in Cuenca by Nezu S.A.S.",
    },
}


class Language:
    """Spanish or English, as the pages write it."""

    def __init__(self, code: str) -> None:
        self.code = code

    @property
    def is_spanish(self) -> bool:
        return self.code == "es"

    @property
    def other(self) -> Language:
        return ENGLISH if self.is_spanish else SPANISH

    @property
    def root(self) -> str:
        """The way from a page back to web/."""
        return "../" if self.is_spanish else "../../"

    def path(self, name: str) -> str:
        """The path of a page inside web/ ("info/x.html" or "info/en/x.html")."""
        return f"info/{name}" if self.is_spanish else f"info/en/{name}"

    def text(self, key: str, **values: Any) -> str:
        return TEXTS[self.code][key].format(**values)

    def join(self, elements: list[str]) -> str:
        if len(elements) <= 1:
            return "".join(elements)
        return ", ".join(elements[:-1]) + f" {self.text('and')} " + elements[-1]

    def time(self, hhmm: str) -> str:
        return self.text("midnight") if hhmm in ("24:00", "00:00") else hhmm

    def weekday(self, day: str) -> str:
        """A day of the week, from its name in Spanish (as in the data)."""
        return day if self.is_spanish else DAYS_EN.get(day, day)

    def weekdays(self, days: list[str]) -> str:
        """ "los lunes, miércoles y viernes" or "Mondays, Wednesdays and Fridays"."""
        if not self.is_spanish:
            return self.join([self.weekday(day) + "s" for day in days])
        plurals = [day + "s" if day in ("sábado", "domingo") else day for day in days]
        return "los " + self.join(plurals)

    def date(self, iso: str) -> str:
        day = date.fromisoformat(iso)
        weekday = self.weekday(DAYS_ES[day.weekday()])
        if self.is_spanish:
            return f"{weekday} {day.day} de {MONTHS_ES[day.month - 1]}"
        return f"{weekday} {MONTHS_EN[day.month - 1]} {day.day}"


SPANISH = Language("es")
ENGLISH = Language("en")
