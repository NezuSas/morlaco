"""Opens an issue for each press note that seems to announce a water cut, only once.

Reads from WATER_NOTICES what `morlaco water-notices` wrote: one note per line, in JSON.
"""

import json
import os
import subprocess

LABEL = "corte-agua"


def gh(*arguments: str) -> str:
    result = subprocess.run(
        ["gh", *arguments], check=True, capture_output=True, text=True, encoding="utf-8"
    )
    return result.stdout


def plain(text: str) -> str:
    """The text without "@": in an issue it would notify whoever has that name on GitHub."""
    return text.replace("@", "")


def report(notice: dict[str, str]) -> None:
    title, summary = plain(notice["titulo"]), plain(notice["resumen"])
    body = (
        f"El Mercurio publicó el {notice['publicado']} una nota que parece anunciar un corte "
        f"de agua:\n\n**{title}**\n\n{summary}\n\n{notice['enlace']}\n\n"
        "Para publicarlo, lee la nota y copia el corte (fecha, horario, sectores y fuente) a "
        "`datos/manual/agua.json`. Si no es un corte de ETAPA en Cuenca, añade el enlace a "
        "`descartados`. Luego cierra este aviso."
    )
    heading = f"Corte de agua por revisar: {title}"[:250]
    gh("issue", "create", "--label", LABEL, "--title", heading, "--body", body)


def main() -> None:
    notices = [json.loads(line) for line in os.environ["WATER_NOTICES"].splitlines() if line]
    if not notices:
        print("No water cuts to review.")
        return
    gh("label", "create", LABEL, "--color", "1f4a96",
       "--description", "Corte de agua por revisar", "--force")  # fmt: skip
    reported = gh("issue", "list", "--label", LABEL, "--state", "all", "--limit", "200",
                  "--json", "body", "--jq", ".[].body")  # fmt: skip
    for notice in notices:
        if notice["enlace"] not in reported:
            report(notice)


main()
