"""Imprime el texto limpio de una nota de El Mercurio, para leer un corte de agua.

Uso: python .claude/skills/corte-de-agua/leer_nota.py <url de la nota>

Usa la API pública de WordPress del diario (la misma que lee `morlaco actualizar agua`),
así no hace falta abrir la página con anuncios. Imprime la fecha de publicación, el
enlace, el título y el texto, en UTF-8.
"""

from __future__ import annotations

import html
import json
import re
import sys
import urllib.request
from urllib.parse import urlencode, urlsplit

API = "https://elmercurio.com.ec/wp-json/wp/v2/posts"


def slug(url: str) -> str:
    partes = [p for p in urlsplit(url).path.split("/") if p]
    if not partes:
        raise SystemExit(f"No entiendo el enlace: {url}")
    return partes[-1]


def texto(fragmento: str) -> str:
    sin_codigo = fragmento
    for etiqueta in ("script", "style"):
        sin_codigo = re.sub(f"<{etiqueta}[ >].*?</{etiqueta}>", " ", sin_codigo, flags=re.S | re.I)
    sin_etiquetas = re.sub(r"<[^>]+>", " ", sin_codigo)
    return re.sub(r"\s+", " ", html.unescape(sin_etiquetas)).strip()


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    url = sys.argv[1]
    if "elmercurio.com.ec" not in url:
        raise SystemExit("Solo sé leer notas de elmercurio.com.ec; abre esta nota a mano.")
    consulta = urlencode({"slug": slug(url), "_fields": "date,link,title,content"})
    peticion = urllib.request.Request(f"{API}?{consulta}", headers={"User-Agent": "Morlaco"})
    with urllib.request.urlopen(peticion, timeout=60) as respuesta:
        notas = json.loads(respuesta.read())
    if not notas:
        raise SystemExit(f"El Mercurio no devolvió ninguna nota para {url}")
    nota = notas[0]
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"Publicada: {nota['date']}")
    print(f"Enlace: {nota['link']}")
    print(f"Título: {texto(nota['title']['rendered'])}")
    print()
    print(texto(nota["content"]["rendered"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
