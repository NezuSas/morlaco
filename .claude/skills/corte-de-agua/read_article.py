"""Prints the clean text of an El Mercurio article, to read a water outage.

Usage: python .claude/skills/corte-de-agua/read_article.py <URL of the article>

It uses the newspaper's public WordPress API (the same one `morlaco update agua` reads), so
there is no need to open the page with ads. It prints the publication date, the link, the title
and the text, in UTF-8.
"""

from __future__ import annotations

import html
import json
import re
import sys
import urllib.request
from dataclasses import dataclass
from urllib.parse import urlencode, urlsplit

API = "https://elmercurio.com.ec/wp-json/wp/v2/posts"


@dataclass(frozen=True)
class Article:
    date: str
    link: str
    title: str
    text: str


class ElMercurio:
    """The articles of the newspaper, by their link."""

    def article(self, url: str) -> Article:
        if "elmercurio.com.ec" not in url:
            raise SystemExit("Solo sé leer notas de elmercurio.com.ec; abre esta nota a mano.")
        query = urlencode({"slug": self._slug(url), "_fields": "date,link,title,content"})
        request = urllib.request.Request(f"{API}?{query}", headers={"User-Agent": "Morlaco"})
        with urllib.request.urlopen(request, timeout=60) as response:
            posts = json.loads(response.read())
        if not posts:
            raise SystemExit(f"El Mercurio no devolvió ninguna nota para {url}")
        post = posts[0]
        return Article(
            post["date"],
            post["link"],
            self._plain_text(post["title"]["rendered"]),
            self._plain_text(post["content"]["rendered"]),
        )

    @staticmethod
    def _slug(url: str) -> str:
        parts = [part for part in urlsplit(url).path.split("/") if part]
        if not parts:
            raise SystemExit(f"No entiendo el enlace: {url}")
        return parts[-1]

    @staticmethod
    def _plain_text(fragment: str) -> str:
        for tag in ("script", "style"):
            fragment = re.sub(f"<{tag}[ >].*?</{tag}>", " ", fragment, flags=re.S | re.I)
        without_tags = re.sub(r"<[^>]+>", " ", fragment)
        return re.sub(r"\s+", " ", html.unescape(without_tags)).strip()


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    article = ElMercurio().article(sys.argv[1])
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"Publicada: {article.date}")
    print(f"Enlace: {article.link}")
    print(f"Título: {article.title}")
    print()
    print(article.text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
