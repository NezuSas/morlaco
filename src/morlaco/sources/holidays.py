"""Notices of days off by decree, found in the press.

The holidays set by law are known months ahead, but the Government also decrees days off or
moves holidays with two or three weeks' notice (for example, Friday 20 November 2026, Executive
Decree 507). There is no readable official registry: they appear in the Registro Oficial and in
the press. This source looks in El Mercurio for recent articles whose headline announces a day
off, a decreed holiday or a moved one, and stores them as notices *to review*: they do not change
the page. The daily review lists them until a person adds the day to datos/manual/feriados.json
or discards the article.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from morlaco.common import SourceResult, strip_accents
from morlaco.sources import el_mercurio
from morlaco.sources.base import Source

DAYS = 30
# WordPress requires every word, so searches must be precise. "día de descanso" or "suspensión
# jornada" return any article, because the API ignores short words.
SEARCHES = (
    "feriado decreto",
    "feriado nacional",
    "feriado traslado",
    "descanso obligatorio",
    "jornada laboral",
)
# The headline speaks of a day without work…
_TOPIC = re.compile(r"\b(feriados?|descanso|jornada laboral)\b")
# …and of a decision about it, not of tourism or of what opens that day.
_DECISION = re.compile(
    r"\b(decret\w*|descanso|suspension|suspende\w*|traslad\w*|tendra|habra|nacional|"
    r"recuperable|obligatorio)\b"
)


def is_day_off_notice(title: str) -> bool:
    """Does the headline announce a day off, a decreed holiday or a moved one?"""
    headline = strip_accents(title.lower())
    return bool(_TOPIC.search(headline) and _DECISION.search(headline))


def parse_notes(content: bytes) -> list[dict[str, Any]]:
    """The articles of a page of the API that announce a day off."""
    return [
        article.as_notice()
        for article in el_mercurio.read_articles(content)
        if is_day_off_notice(article.title)
    ]


def pending(notices: dict[str, Any], holidays: dict[str, Any]) -> list[dict[str, Any]]:
    """The articles nobody has reviewed: published since the holiday list was last reviewed, not
    the source of any day and not discarded."""
    reviewed = {d.get("fuente", {}).get("url") for d in holidays.get("dias", [])}
    reviewed |= {d.get("enlace") for d in holidays.get("descartados", [])}
    last_review = str(holidays.get("metadata", {}).get("revisado", ""))
    return [
        n
        for n in notices.get("avisos", [])
        if n.get("enlace") not in reviewed and n.get("publicado", "") >= last_review
    ]


class HolidayNoticesSource(Source):
    """Press notices of days off by decree, for a person to review."""

    key = "feriados"

    def fetch(self) -> SourceResult:
        start = self._today() - timedelta(days=DAYS)
        notices = el_mercurio.search_notices(self._download, SEARCHES, start, parse_notes)
        return SourceResult(
            files={"feriados/avisos.json": self._file(notices, start)},
            summary={"avisos": len(notices)},
        )

    @staticmethod
    def _file(notices: list[dict[str, Any]], start: date) -> dict[str, Any]:
        return el_mercurio.notices_file(
            "Avisos de días de descanso por revisar",
            "Notas cuyo título anuncia un día de descanso, un feriado decretado o un "
            "traslado. No cambian la página: una persona las lee y añade el día a "
            "datos/manual/feriados.json, o descarta la nota.",
            notices,
            start,
            page=el_mercurio.HOME_PAGE,
        )
