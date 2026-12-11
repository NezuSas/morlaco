"""Reads news articles from El Mercurio, Cuenca's newspaper, through its public API (WordPress).

Several public notices (water cuts, road closures, power cuts, days off by decree) have no open
source: the newspaper is where they can be read. This module only knows the newspaper: how to
search it and how to read an article. What counts as a notice is decided by whoever uses it.
"""

from __future__ import annotations

import html
import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any
from urllib.parse import urlencode

from morlaco import network
from morlaco.common import MONTHS, WEEKDAYS, decode, strip_accents

API = "https://elmercurio.com.ec/wp-json/wp/v2/posts"
HOME_PAGE = "https://elmercurio.com.ec/"
CUENCA_PAGE = "https://elmercurio.com.ec/cuenca/"
_EXCERPT_LENGTH = 400

# "20 de noviembre de 2026", "este viernes" and "entre las 09:00 y las 18:00" (or "de 08h00 a
# 16h00").
_DATE = re.compile(rf"\b(\d{{1,2}}) de ({'|'.join(MONTHS)})(?: del? (\d{{4}}))?\b")
_THIS_DAY = re.compile(rf"\beste ({'|'.join(WEEKDAYS)})\b")
# "sábado 5 y domingo 6 de diciembre", "del 5 al 7 de diciembre": a closure of several days.
# The month of the first day may be missing. Not "09:00 a 12 de...": that is an hour.
_SEVERAL_DAYS = re.compile(
    rf"(?<![\d:h])(\d{{1,2}})(?: de ({'|'.join(MONTHS)}))?(?: del? \d{{4}})?,? (?:y|al?|hasta)"
    rf" (?:el )?(?:(?:{'|'.join(WEEKDAYS)}),? )?(\d{{1,2}}) de ({'|'.join(MONTHS)})\b"
    r"(?: del? (\d{4}))?"
)
_UNTIL_DAY = re.compile(
    rf"\bhasta el (?:(?:{'|'.join(WEEKDAYS)}),? )?(\d{{1,2}} de (?:{'|'.join(MONTHS)})\b"
    r"(?: del? \d{4})?)"
)
# What follows is the headlines of other articles, with their own dates.
_OTHER_ARTICLES = re.compile(r"\b(?:mas noticias|le puede interesar)\b.*")
_TIME_RANGE = re.compile(r"\b(\d{1,2})[:h](\d{2})\D{1,20}?(\d{1,2})[:h](\d{2})\b")
# Cuts are announced a few days ahead: a date further away is something else (works, a deadline).
_MAX_DAYS_AHEAD = 14


def plain_text(fragment: str) -> str:
    """The plain text of a WordPress HTML fragment."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment or ""))).strip()


@dataclass(frozen=True)
class Article:
    """A news article, with its texts already in plain text."""

    title: str
    body: str
    excerpt: str
    published: str
    link: str | None
    #: Date and time of publication, to tell which of two articles is the newest.
    moment: str = ""

    @classmethod
    def from_api(cls, post: dict[str, Any]) -> Article:
        return cls(
            title=plain_text(post.get("title", {}).get("rendered", "")),
            body=plain_text(post.get("content", {}).get("rendered", "")),
            excerpt=plain_text(post.get("excerpt", {}).get("rendered", "")),
            published=str(post.get("date", ""))[:10],
            link=post.get("link"),
            moment=str(post.get("date", "")),
        )

    def as_notice(self) -> dict[str, Any]:
        """The fields every published notice has."""
        return {
            "publicado": self.published,
            "titulo": self.title,
            "enlace": self.link,
            "resumen": self.excerpt[:_EXCERPT_LENGTH],
        }


def read_articles(content: bytes) -> list[Article]:
    """The articles of a page of the API."""
    posts = json.loads(decode(content))
    if not isinstance(posts, list):
        raise ValueError("La API de El Mercurio no devolvió una lista")
    return [Article.from_api(post) for post in posts]


def read_schedule(body: str, published: str, title: str = "") -> dict[str, str | None]:
    """The day and hours an article announces, or None for whatever cannot be read.

    Takes the first written date ("20 de noviembre") between the day of the article and two
    weeks later; failing that, the "este viernes" that follows the article. If it announces
    several days ("sábado 5 y domingo 6"), `fecha` is the first one and `fecha_fin` the last;
    with a single day there is no `fecha_fin`. The hours are those of the range the article
    gives ("entre las 09:00 y las 18:00"); if it gives several, there is no telling which is
    the last, so they stay empty. It is an automatic reading: it is good enough to know until
    when to show the notice, and the page presents it as "por confirmar".
    """
    try:
        article_day = date.fromisoformat(published)
    except ValueError:
        return {"fecha": None, "desde": None, "hasta": None}
    flat_body = _OTHER_ARTICLES.sub("", strip_accents(body.lower()))
    flat = f"{strip_accents(title.lower())}. {flat_body}"
    start, until = _hours(flat_body)
    if days := _several_days(flat, article_day):
        first, last = days
    else:
        first = last = _written_date(flat_body, article_day) or _this_weekday(flat, article_day)
        if first and (end := _until_day(flat_body, article_day)):
            last = max(first, end)
    schedule = {"fecha": first.isoformat() if first else None, "desde": start, "hasta": until}
    if first and last and last > first:
        schedule["fecha_fin"] = last.isoformat()
    return schedule


def _several_days(flat: str, article_day: date) -> tuple[date, date] | None:
    """The first and last days of an announcement that joins two of them, or None."""
    for day, month, last_day, last_month, year in _SEVERAL_DAYS.findall(flat):
        first = _written_date(f"{day} de {month or last_month}", article_day)
        last = _written_date(f"{last_day} de {last_month}{year and f' de {year}'}", article_day)
        if first and last and first < last:
            return first, last
    return None


def _until_day(flat: str, article_day: date) -> date | None:
    found = _UNTIL_DAY.search(flat)
    return _written_date(found.group(1), article_day) if found else None


def _written_date(flat: str, article_day: date) -> date | None:
    for day, month, year in _DATE.findall(flat):
        for candidate_year in [int(year)] if year else [article_day.year, article_day.year + 1]:
            try:
                candidate = date(candidate_year, MONTHS[month], int(day))
            except ValueError:
                continue
            if 0 <= (candidate - article_day).days <= _MAX_DAYS_AHEAD:
                return candidate
    return None


def _this_weekday(flat: str, article_day: date) -> date | None:
    found = _THIS_DAY.search(flat)
    if not found:
        return None
    return article_day + timedelta(days=(WEEKDAYS[found.group(1)] - article_day.isoweekday()) % 7)


def _hours(flat: str) -> tuple[str | None, str | None]:
    """The article's only range of hours; None if it gives none or several different ones."""
    ranges = set()
    for h1, m1, h2, m2 in _TIME_RANGE.findall(flat):
        if int(h1) < 24 and int(h2) <= 24 and int(m1) < 60 and int(m2) < 60:
            ranges.add((f"{int(h1):02d}:{m1}", f"{int(h2):02d}:{m2}"))
    start, until = ranges.pop() if len(ranges) == 1 else ("", "")
    return (start, until) if start < until else (None, None)


def search_url(start: date, words: str) -> str:
    """The URL of the articles published since `start` that contain every one of `words`."""
    params = {
        "search": words,
        "after": f"{start.isoformat()}T00:00:00",
        "per_page": 100,
        "orderby": "date",
        "_fields": "date,link,title,excerpt,content",
    }
    return f"{API}?{urlencode(params)}"


def search_notices(
    download: network.Downloader,
    searches: Iterable[str],
    start: date,
    parse: Callable[[bytes], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    """The notices of several searches, each article once, newest first."""
    seen: dict[str, dict[str, Any]] = {}
    for words in searches:
        for notice in parse(download(search_url(start, words))):
            seen.setdefault(notice["enlace"], notice)
    return sorted(seen.values(), key=lambda n: (n["publicado"], n["enlace"]), reverse=True)


def notices_file(
    title: str, note: str, notices: list[dict[str, Any]], start: date, page: str = CUENCA_PAGE
) -> dict[str, Any]:
    """The data file that publishes a list of notices. The doubtful ones go apart: nobody shows
    them, a person reads them."""
    doubtful = [n for n in notices if n.get("dudoso")]
    file = {
        "metadata": {
            "titulo": title,
            "fuente": "El Mercurio (Cuenca)",
            "pagina": page,
            "datos": API,
            "desde": start.isoformat(),
            "nota": note,
        },
        "avisos": [n for n in notices if not n.get("dudoso")],
    }
    if doubtful:
        keys = ("publicado", "titulo", "enlace")
        file["dudosos"] = [{key: notice[key] for key in keys} for notice in doubtful]
    return file
