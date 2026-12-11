"""Water cut notices in Cuenca, found in the press.

ETAPA EP does not publish its cuts in a readable format: that section of its website has been
abandoned since February 2025 and it announces them on social media. El Mercurio does publish
each notice, with areas, date and hours. This source looks for recent articles whose headline
speaks of a water cut and stores them as *unconfirmed* notices. The page shows at once the ones
that quote ETAPA, marked "por confirmar" and linked to the article (a cut announced in the
afternoon for the next morning cannot wait for someone to read it); once a person reviews the
notice, they copy it to datos/manual/agua.json or discard it.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

from morlaco import network
from morlaco.common import SourceResult, strip_accents
from morlaco.sources import el_mercurio
from morlaco.sources.base import Source
from morlaco.sources.press import PressNoticesReader, names_cuenca

DAYS = 21
# WordPress requires every word of the search: several precise searches cover more than a single
# one for "agua", which brings a hundred articles on any topic and does not reach back 3 weeks.
SEARCHES = (
    "agua potable",
    "corte agua",
    "cortes agua",
    "suspensión agua",
    "racionamiento agua",
    "ETAPA agua",
)
# The headline speaks of water and of being left without it.
_WATER = re.compile(r"\bagua\b")
_OUTAGE = re.compile(
    r"\b(cortes?|suspension(es)?|suspend(e|en|era|eran|io|ieron)|racionamientos?|racionar|racionan|"
    r"sin (el )?(servicio|suministro)|(sin|cortan?( el)?) agua|"
    r"no (tiene|tienen|tendra|tendran|hay|habra|contara|contaran|llega|llegara)( con)?"
    r"( (el|servicio|suministro|de))* agua|"
    r"(afecta|afectan|afectara|interrumpe|interrumpen|interrumpira)( el| la)? "
    r"(servicio|suministro|abastecimiento|distribucion)|"
    r"interrupcion(es)?|interrumpid[oa]s?|intermitencias?|desabastecimiento)\b"
)
# The article denies a cut, fears one or says it is over.
_DENIAL = re.compile(
    r"\b(no habra (cortes?|suspension|racionamientos?)|descartan?|niegan?|temen|"
    r"se (restablece|restablecio|normaliza|normalizo))\b"
)
# Words that go with a cut without announcing it: an article with them is worth a look.
_STRONG_HINT = re.compile(
    r"\b(falta|escasez|turbiedad|racionamientos?|rotura|fuga|tanqueros?|plan de contingencia)\b"
)
_HINT = re.compile(
    r"\b(sequia|estiaje|danos?|emergencia|planta|tuberias?|distribucion|abastecimiento|sectores)\b"
)
_WATER_OR_ETAPA = re.compile(r"\b(agua|etapa)\b")
_BODY_OUTAGE = re.compile(
    r"\b(cortes? (de|del) (servicio de )?agua|suspension del servicio|suspendera el servicio|"
    r"sin (el )?(servicio|agua|suministro)|no (tienen|tendran) agua|"
    r"racionamientos?|intermitencias?)\b"
)
# Other cantons with their own water company: neither ETAPA nor Cuenca.
_OTHER_CANTON = re.compile(
    r"\b(azogues|gualaceo|paute|giron|sigsig|biblian|canar|loja|quito|guayaquil)\b"
)


def is_outage_notice(title: str, content: str = "") -> bool:
    """Does the article announce a water cut in Cuenca? The headline decides."""
    headline = strip_accents(title.lower())
    if not (_WATER.search(headline) and _OUTAGE.search(headline)) or _DENIAL.search(headline):
        return False
    return _is_about_cuenca(headline, strip_accents(content.lower()))


def is_doubtful(title: str, content: str = "") -> bool:
    """Could the article be about a water cut, although its headline does not say so?

    Nothing is shown to people for these: a person reads them (see review_report.py)."""
    headline = strip_accents(title.lower())
    body = strip_accents(content.lower())
    if is_outage_notice(title, content) or not _WATER_OR_ETAPA.search(headline):
        return False
    hinted = _HINT.search(headline) or _OUTAGE.search(headline)
    possible = _STRONG_HINT.search(headline) or (hinted and _BODY_OUTAGE.search(body))
    return bool(possible) and _is_about_cuenca(headline, body)


def _is_about_cuenca(headline: str, body: str) -> bool:
    """An article about Cuenca names ETAPA, the city or one of its parishes."""
    if "cuenca" in headline:
        return True
    return not _OTHER_CANTON.search(headline) and names_cuenca(f"{headline} {body}")


def parse_notes(content: bytes) -> list[dict[str, Any]]:
    """The water cut notices of a page of the API, newest first, and the doubtful articles, marked
    as such."""
    notices = [
        {
            **article.as_notice(),
            "menciona_etapa": "etapa" in strip_accents(article.body.lower()),
            **el_mercurio.read_schedule(article.body, article.published, article.title),
            **({"dudoso": True} if is_doubtful(article.title, article.body) else {}),
        }
        for article in el_mercurio.read_articles(content)
        if is_outage_notice(article.title, article.body) or is_doubtful(article.title, article.body)
    ]
    return sorted(notices, key=lambda n: n["publicado"], reverse=True)


def pending(notices: dict[str, Any], confirmed: dict[str, Any]) -> list[dict[str, Any]]:
    """The notices nobody has reviewed: neither copied as a cut nor discarded."""
    reviewed = {c.get("fuente", {}).get("url") for c in confirmed.get("cortes", [])}
    reviewed |= {d.get("enlace") for d in confirmed.get("descartados", [])}
    return [n for n in notices.get("avisos", []) if n.get("enlace") not in reviewed]


def unconfirmed(
    notices: dict[str, Any], confirmed: dict[str, Any], today: date
) -> list[dict[str, Any]]:
    """The notices the page shows without waiting for anyone: they quote ETAPA, are still
    pending and their cut has not passed. Without a date, they last two days from publication."""
    oldest = (today - timedelta(days=2)).isoformat()

    def is_current(notice: dict[str, Any]) -> bool:
        if last_day := notice.get("fecha_fin") or notice.get("fecha"):
            return last_day >= today.isoformat()
        return notice.get("publicado", "") >= oldest

    current = [n for n in pending(notices, confirmed) if n.get("menciona_etapa") and is_current(n)]
    return sorted(current, key=lambda n: (n.get("fecha") or n.get("publicado", ""), n["enlace"]))


class WaterNoticesSource(Source):
    """Water cut notices and, in the same pass, the other press notices (road closures and power
    cuts): they share the API and so are checked as often as the water."""

    key = "agua"

    def __init__(
        self,
        download: network.Downloader = network.download,
        today: Callable[[], date] = date.today,
    ) -> None:
        super().__init__(download, today)
        self._press = PressNoticesReader(download, today)

    def fetch(self) -> SourceResult:
        start = self._today() - timedelta(days=DAYS)
        notices = el_mercurio.search_notices(self._download, SEARCHES, start, parse_notes)
        water_file = self._file(notices, start)
        press_files, failures = self._press.read()
        return SourceResult(
            files={"agua/avisos.json": water_file, **press_files},
            summary={"avisos": len(water_file["avisos"]), **self._press_summary(press_files)},
            warnings=failures,
        )

    @staticmethod
    def _file(notices: list[dict[str, Any]], start: date) -> dict[str, Any]:
        return el_mercurio.notices_file(
            "Avisos de cortes de agua por confirmar",
            "Notas cuyo título anuncia un corte de agua. Las que citan a ETAPA se "
            "muestran en la página como 'por confirmar' hasta que pasa su fecha; una persona las "
            "lee y copia los cortes confirmados a datos/manual/agua.json o las descarta. La fecha "
            "y el horario se leen de la nota automáticamente y pueden faltar. Si dura varios días, "
            "fecha es el primero y fecha_fin, el último.",
            notices,
            start,
        )

    @staticmethod
    def _press_summary(press_files: dict[str, Any]) -> dict[str, int]:
        """How many notices each press file has: 'movilidad/cierres.json' -> cierres_movilidad."""
        summary = {}
        for path, content in press_files.items():
            folder, name = path.split("/")
            notices = content.get("avisos", content.get("vias", []))
            summary[f"{name.removesuffix('.json')}_{folder}"] = len(notices)
        return summary
