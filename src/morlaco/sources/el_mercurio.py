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

    @classmethod
    def from_api(cls, post: dict[str, Any]) -> Article:
        return cls(
            title=plain_text(post.get("title", {}).get("rendered", "")),
            body=plain_text(post.get("content", {}).get("rendered", "")),
            excerpt=plain_text(post.get("excerpt", {}).get("rendered", "")),
            published=str(post.get("date", ""))[:10],
            link=post.get("link"),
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


def read_schedule(body: str, published: str) -> dict[str, str | None]:
    """The day and hours an article announces, or None for whatever cannot be read.

    Takes the first written date ("20 de noviembre") between the day of the article and two
    weeks later; failing that, the "este viernes" that follows the article. The hours are the
    first range ("entre las 09:00 y las 18:00"). It is an automatic reading: it is good enough
    to know until when to show the notice, and the page presents it as "por confirmar".
    """
    try:
        article_day = date.fromisoformat(published)
    except ValueError:
        return {"fecha": None, "desde": None, "hasta": None}
    flat = strip_accents(body.lower())
    day = _written_date(flat, article_day) or _this_weekday(flat, article_day)
    start, until = _hours(flat)
    return {"fecha": day.isoformat() if day else None, "desde": start, "hasta": until}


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
    for h1, m1, h2, m2 in _TIME_RANGE.findall(flat):
        start, until = f"{int(h1):02d}:{m1}", f"{int(h2):02d}:{m2}"
        valid = int(h1) < 24 and int(h2) <= 24 and int(m1) < 60 and int(m2) < 60
        if valid and start < until:
            return start, until
    return None, None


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
    """The data file that publishes a list of notices."""
    return {
        "metadata": {
            "titulo": title,
            "fuente": "El Mercurio (Cuenca)",
            "pagina": page,
            "datos": API,
            "desde": start.isoformat(),
            "nota": note,
        },
        "avisos": notices,
    }
