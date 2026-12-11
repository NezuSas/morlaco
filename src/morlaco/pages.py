"""Static pages that search engines can read: one per garbage zone, the on-duty pharmacies of
the week and the water cuts, in Spanish and English, plus the sitemap.

They say in simple HTML what people search for ("horario de basura zona 4 Cuenca",
"farmacias de turno hoy Cuenca") and lead to the Cuenca Hoy app. The bot regenerates them on
every update; they do not carry today's date, so they only change when the data does.
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from collections.abc import Iterable, Iterator
from datetime import date
from html import escape
from pathlib import Path
from typing import Any
from urllib.parse import quote

from morlaco.output import DataReader
from morlaco.page_language import ENGLISH, SPANISH, Language
from morlaco.sources.water import unconfirmed
from morlaco.street_zones import street_zones_json

SITE = "https://nezusas.github.io/morlaco/"
WEB = SITE + "web/"
# The streets and their garbage zones, read by web/basura.html.
STREETS_FILE = "info/calles.json"


class Page(ABC):
    """A complete page in the style of Cuenca Hoy, with its metadata and its translation."""

    image = "images/share.png"
    image_size = (1200, 630)

    def __init__(self, language: Language) -> None:
        self.language = language

    @property
    @abstractmethod
    def name(self) -> str:
        """The name of the file."""

    @property
    @abstractmethod
    def title(self) -> str: ...

    @property
    @abstractmethod
    def description(self) -> str: ...

    @abstractmethod
    def body(self) -> str:
        """The HTML of the content, below the title and the description."""

    @property
    def structured_data(self) -> dict[str, Any] | None:
        """The schema.org data for search engines, if any."""
        return None

    @property
    def path(self) -> str:
        """The path of the page inside web/."""
        return self.language.path(self.name)

    def _text(self, key: str, **values: Any) -> str:
        return self.language.text(key, **values)

    def html(self) -> str:
        language, other = self.language, self.language.other
        code, spanish, root = language.code, language.is_spanish, language.root
        title, description = escape(self.title), escape(self.description)
        url = WEB + self.path
        other_url = WEB + other.path(self.name)
        other_href = f"en/{self.name}" if spanish else f"../{self.name}"
        structured = json.dumps(self.structured_data, ensure_ascii=False)
        ld = (
            f'\n    <script type="application/ld+json">{structured}</script>'
            if self.structured_data
            else ""
        )
        return f"""<!doctype html>
<html lang="{"es-EC" if spanish else "en"}">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{title} | Cuenca Hoy</title>
    <meta name="description" content="{description}" />
    <link rel="canonical" href="{url}" />
    <link rel="alternate" hreflang="{code}" href="{url}" />
    <link rel="alternate" hreflang="{other.code}" href="{other_url}" />
    <meta name="color-scheme" content="light dark" />
    <meta name="theme-color" content="#fcf0f2" media="(prefers-color-scheme: light)" />
    <meta name="theme-color" content="#2e2427" media="(prefers-color-scheme: dark)" />
    <meta property="og:type" content="website" />
    <meta property="og:site_name" content="Cuenca Hoy" />
    <meta property="og:locale" content="{"es_EC" if spanish else "en_US"}" />
    <meta property="og:title" content="{title}" />
    <meta property="og:description" content="{description}" />
    <meta property="og:url" content="{url}" />
    <meta property="og:image" content="{WEB}{self.image}" />
    <meta property="og:image:width" content="{self.image_size[0]}" />
    <meta property="og:image:height" content="{self.image_size[1]}" />
    <meta name="twitter:card" content="summary_large_image" />
    <link rel="icon" href="{root}images/icon.svg" type="image/svg+xml" />
    <link rel="stylesheet" href="{root}css/pages.css" />{ld}
  </head>
  <body>
    <header class="topbar">
      <a class="brand" href="{root}" aria-label="Cuenca Hoy">
        <svg class="logo-mark" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
          <rect width="24" height="24" rx="6" />
          <path d="M3.5 15.5a3 3 0 0 1 6 0V19h-6zM14.5 15.5a3 3 0 0 1 6 0V19h-6zM8 12.5a4 4 0 0 1 8 0V19H8zM12 8.5v-3M6.5 12.5v-1.6M17.5 12.5v-1.6M2.5 19h19" />
        </svg>
        <span>Cuenca Hoy</span>
      </a>
      <div class="topbar-actions">
        <a class="topbar-link" href="{other_href}" hreflang="{other.code}" lang="{other.code}">{self._text("other_language")}</a>
      </div>
    </header>
    <div class="banner">
      <h1>{title}</h1>
      <p class="lead">{description}</p>
    </div>
    <main class="content">
{self.body()}
      <p class="info-action"><a class="action-button" href="{root}">{self._text("meet_app")}</a></p>
      <p class="detail credits">{self._text("footer")}</p>
    </main>
  </body>
</html>
"""


class ZonePage(Page):
    """The collection schedule of a garbage zone."""

    image_size = (1280, 640)

    def __init__(self, language: Language, zone: dict[str, Any], numbers: list[int]) -> None:
        super().__init__(language)
        properties = zone["properties"]
        self._number = properties["zona"]
        self._others = [number for number in numbers if number != self._number]
        self._values = {
            "zone": self._number,
            "days": language.weekdays(properties["dias"]),
            "start": properties["desde"],
            "until": language.time(properties["hasta"]),
            "recycling": language.weekday(properties["dia_reciclaje"]),
        }

    @property
    def name(self) -> str:
        return f"basura-zona-{self._number}.html"

    @property
    def title(self) -> str:
        return self._text("zone_title", **self._values)

    @property
    def description(self) -> str:
        return self._text("zone_description", **self._values)

    @property
    def image(self) -> str:
        # Images with the schedule of each zone, made by hand: if EMAC changes a schedule, they
        # have to be made again.
        return f"info/img/zona-{self._number}{'' if self.language.is_spanish else '-en'}.png"

    @property
    def structured_data(self) -> dict[str, Any]:
        return {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": self._text("zone_question", zone=self._number),
                    "acceptedAnswer": {"@type": "Answer", "text": self.description},
                }
            ],
        }

    def body(self) -> str:
        # With webcal: the phone subscribes to the calendar, instead of copying it only once.
        calendar = f"{SITE}datos/recoleccion/calendarios/zona-{self._number}.ics".replace(
            "https:", "webcal:"
        )
        google = f"https://calendar.google.com/calendar/r?cid={quote(calendar, safe='')}"
        return "\n".join(
            [
                _section(
                    f'<p class="summary">{self._escaped("zone_schedule")}</p>',
                    f"<p>{self._escaped('zone_recycling')}</p>",
                    f"<p>{self._escaped('zone_bags')}</p>",
                    f'<p class="detail">{self._escaped("zone_put_out")}</p>',
                ),
                _section(
                    f"<h2>{self._escaped('zone_calendar')}</h2>",
                    _link_row(
                        [
                            (calendar, self._text("calendar_apple")),
                            (google, self._text("calendar_google")),
                        ]
                    ),
                ),
                _section(f"<p>{self._escaped('zone_find')}</p>", _street_button(self.language)),
                _section(
                    f"<h2>{self._text('other_zones')}</h2>",
                    _zone_links(self._others, self.language),
                ),
            ]
        )

    def _escaped(self, key: str) -> str:
        return escape(self._text(key, **self._values))


class PharmaciesPage(Page):
    """The on-duty pharmacies of this week and the next one."""

    name = "farmacias-de-turno.html"

    def __init__(self, language: Language, duties: dict[str, Any], today: date) -> None:
        super().__init__(language)
        self._duties = duties
        self._today = today

    @property
    def title(self) -> str:
        return self._text("pharmacies_title")

    @property
    def description(self) -> str:
        return self._text("pharmacies_description")

    def body(self) -> str:
        shifts = self._duties.get("turnos", [])
        today = self._today.isoformat()
        # Shifts change at 6 in the morning and this page may be made before that, or be a day
        # old: the one that ends today stays, and the page itself hides it once it is over.
        current = [s for s in shifts if s["inicio"] <= today <= s["fin"]]
        following = [s for s in shifts if current and s["inicio"] == current[-1]["fin"]]
        sections = [
            _section(
                f"<h2>{self._dates(shift)}</h2>",
                _pharmacy_list(shift["farmacias"]),
                until=f"{shift['fin']}T06:00:00-05:00",
            )
            for shift in current + following
        ]
        if all(shift["fin"] == today for shift in current):
            sections.append(
                _section(f'<p class="notice">{escape(self._text("pharmacies_none"))}</p>')
            )
        metadata = self._duties.get("metadata", {})
        pdf = (metadata.get("pdfs") or [metadata.get("pagina", "")])[-1]
        sections.append(
            _section(
                f'<p class="detail">{escape(self._text("pharmacies_note"))} '
                f'{self._text("source")}: <a href="{escape(pdf)}">ARCSA</a>.</p>'
            )
        )
        sections.append(_HIDE_ENDED)
        return "\n".join(sections)

    def _dates(self, shift: dict[str, Any]) -> str:
        begin, end = self.language.date(shift["inicio"]), self.language.date(shift["fin"])
        return escape(self._text("pharmacies_shift", begin=begin, end=end))


class WaterPage(Page):
    """The water cuts to come, confirmed or not."""

    name = "cortes-de-agua.html"

    def __init__(
        self,
        language: Language,
        water: dict[str, Any],
        notices: dict[str, Any],
        today: date,
    ) -> None:
        super().__init__(language)
        self._unconfirmed = unconfirmed(notices, water, today)
        self._outages = sorted(
            (c for c in water.get("cortes", []) if c.get("fecha", "") >= today.isoformat()),
            key=lambda c: (c["fecha"], c.get("desde", "")),
        )

    @property
    def title(self) -> str:
        return self._text("water_title")

    @property
    def description(self) -> str:
        return self._text("water_description")

    def body(self) -> str:
        sections = []
        if self._outages:
            sections.append(_section(_outage_list(map(self._outage, self._outages))))
        elif not self._unconfirmed:
            sections.append(_section(f'<p class="summary">{escape(self._text("water_none"))}</p>'))
        if self._unconfirmed:
            sections.append(self._unconfirmed_section())
        sections.append(_section(f'<p class="detail">{escape(self._text("water_note"))}</p>'))
        return "\n".join(sections)

    def _outage(self, outage: dict[str, Any]) -> str:
        text = outage.get(self.language.code) or outage.get("es", {})
        source = outage["fuente"]
        return (
            f'<li><span class="schedule">{escape(self._schedule(outage))}</span>'
            f"{escape(text.get('sectores', ''))}"
            f'<span class="frequency">{self._text("source")}: '
            f'<a href="{escape(source["url"])}">{escape(source["nombre"])}</a></span></li>'
        )

    def _unconfirmed_section(self) -> str:
        """The articles that quote ETAPA and nobody has reviewed, said to be unconfirmed."""
        return _section(
            f"<h2>{escape(self._text('water_unconfirmed'))}</h2>",
            _outage_list(map(self._unconfirmed_notice, self._unconfirmed)),
            f'<p class="detail">{escape(self._text("water_unconfirmed_note"))}</p>',
        )

    def _unconfirmed_notice(self, notice: dict[str, Any]) -> str:
        if notice.get("fecha") and notice.get("desde") and notice.get("hasta"):
            when = self._schedule(notice)
        elif notice.get("fecha"):
            when = self.language.date(notice["fecha"])
        else:
            when = self._text("water_published", day=self.language.date(notice["publicado"]))
        return (
            f'<li><span class="schedule">{escape(when)}</span>{escape(notice["titulo"])}'
            f'<span class="frequency"><a href="{escape(notice["enlace"])}">'
            f"{self._text('water_read')}</a></span></li>"
        )

    def _schedule(self, outage: dict[str, Any]) -> str:
        """The day and the hours of a cut."""
        return self._text(
            "water_cut",
            day=self.language.date(outage["fecha"]),
            start=outage["desde"],
            until=self.language.time(outage["hasta"]),
        )


class IndexPage(Page):
    """The index of the pages."""

    name = "index.html"

    def __init__(self, language: Language, zone_numbers: list[int]) -> None:
        super().__init__(language)
        self._zone_numbers = zone_numbers

    @property
    def title(self) -> str:
        return self._text("index_title")

    @property
    def description(self) -> str:
        return self._text("index_description")

    def body(self) -> str:
        links = {
            PharmaciesPage.name: self._text("pharmacies_title"),
            WaterPage.name: self._text("water_title"),
        }
        return "\n".join(
            [
                _section(f"<h2>{self._text('index_street')}</h2>", _street_button(self.language)),
                _section(
                    f"<h2>{self._text('index_garbage')}</h2>",
                    _zone_links(self._zone_numbers, self.language),
                ),
                *(
                    _section(f'<h2><a href="{href}">{title}</a></h2>')
                    for href, title in links.items()
                ),
            ]
        )


class SiteBuilder:
    """Generates all the pages and the sitemap from the data files."""

    def __init__(self, reader: DataReader, today: date) -> None:
        self._reader = reader
        self._today = today

    def build(self) -> dict[str, str]:
        """The content of each file, by its path inside web/."""
        files = {page.path: page.html() for page in self._pages()}
        files["../sitemap.xml"] = self._sitemap(sorted(files))
        if self._reader.exists(_STREETS):
            files[STREETS_FILE] = self._streets()
        return files

    def write(self, web: Path) -> None:
        """Write the pages into web/info/ and the sitemap next to web/."""
        for path, content in self.build().items():
            destination = (web / path).resolve()
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(content, encoding="utf-8", newline="\n")

    def _pages(self) -> Iterator[Page]:
        zones = sorted(
            self._reader.read_json("recoleccion/zonas.geojson")["features"],
            key=lambda zone: zone["properties"]["zona"],
        )
        numbers = [zone["properties"]["zona"] for zone in zones]
        duties = self._reader.read_json("farmacias/turnos.json")
        water = self._reader.read_json("manual/agua.json")
        # The notices to confirm may be missing (the first time, or if the source failed).
        notices_file = "agua/avisos.json"
        notices = self._reader.read_json(notices_file) if self._reader.exists(notices_file) else {}
        for language in (SPANISH, ENGLISH):
            yield IndexPage(language, numbers)
            for zone in zones:
                yield ZonePage(language, zone, numbers)
            yield PharmaciesPage(language, duties, self._today)
            yield WaterPage(language, water, notices, self._today)

    def _streets(self) -> str:
        rural = self._reader.find_json("manual/basura.json").get("rural", {})
        return street_zones_json(
            self._reader.read_json(_STREETS)["features"],
            self._reader.read_json("recoleccion/zonas.geojson")["features"],
            {code: text for code, text in rural.items() if code in ("es", "en")},
        )

    @staticmethod
    def _sitemap(paths: list[str]) -> str:
        pages = ("", "en/", "basura.html", "datos.html")
        urls = [WEB + path for path in (*pages, *(p.removesuffix("index.html") for p in paths))]
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "".join(f"  <url><loc>{url}</loc></url>\n" for url in urls)
            + "</urlset>\n"
        )


_STREETS = "calles/calles.geojson"

# Hides the shifts that are over, unless nothing else would be left.
_HIDE_ENDED = """      <script>
        // The last two sections, what comes next and the source, always stay.
        for (const section of [...document.querySelectorAll("main > section")].slice(0, -2)) {
          if (Date.now() >= Date.parse(section.dataset.until)) section.hidden = true;
        }
      </script>"""


def _section(*paragraphs: str, until: str | None = None) -> str:
    """A section of the page; `until` is when its content is over, if it is ever over."""
    tag = f'<section data-until="{until}">' if until else "<section>"
    return f"      {tag}\n" + "\n".join(f"        {p}" for p in paragraphs) + "\n      </section>"


def _street_button(language: Language) -> str:
    """The way to the page that gives the days from the street."""
    query = "" if language.is_spanish else "?lang=en"
    href = f"{language.root}basura.html{query}"
    return f'<p><a class="action-button" href="{href}">{language.text("find_street")}</a></p>'


def _link_row(links: list[tuple[str, str]]) -> str:
    items = "".join(f'<li><a href="{escape(href)}">{escape(text)}</a></li>' for href, text in links)
    return f'<ul class="zone-list">{items}</ul>'


def _list(css_class: str, items: list[str]) -> str:
    """A list inside a section, one item per line."""
    return f'<ul class="{css_class}">\n          ' + "\n          ".join(items) + "\n        </ul>"


def _outage_list(items: Iterable[str]) -> str:
    return _list("outages", list(items))


def _zone_links(numbers: list[int], language: Language) -> str:
    """The links to the zones, as a list in a row (without middle dots between them)."""
    word = "Zona" if language.is_spanish else "Zone"
    return _link_row([(f"basura-zona-{n}.html", f"{word} {n}") for n in numbers])


def _pharmacy_list(pharmacies: list[dict[str, Any]]) -> str:
    return _list("pharmacy-list", [_pharmacy(pharmacy) for pharmacy in pharmacies])


def _pharmacy(pharmacy: dict[str, Any]) -> str:
    raw = pharmacy.get("tel") or pharmacy.get("telefono") or ""
    tel = "".join(c for c in raw if c.isdigit() or c == "+")
    readable = _readable_phone(tel, pharmacy.get("telefono") or tel)
    phone = f' <a class="call" href="tel:{tel}">{escape(readable)}</a>' if tel else ""
    return (
        f'<li><span class="pharmacy-text"><strong>{escape(pharmacy["nombre"])}</strong>'
        f"<span>{escape(pharmacy.get('direccion') or '')}</span></span>{phone}</li>"
    )


def _readable_phone(tel: str, raw: str) -> str:
    """The phone written in the usual way: "07 281 2332" or "099 642 8652".

    ARCSA publishes each one in its own way (with or without the area code, without the 0);
    `tel` is already fit for dialling (+593...). An unknown one is left as the source wrote it.
    """
    digits = f"0{tel[4:]}" if tel.startswith("+593") else ""
    if len(digits) == 9 and digits[1] in "234567":
        return f"{digits[:2]} {digits[2:5]} {digits[5:]}"
    if len(digits) == 10 and digits[1] == "9":
        return f"{digits[:3]} {digits[3:6]} {digits[6:]}"
    return raw
