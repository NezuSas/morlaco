"""Lists the unreviewed pharmacy changes and what changed in OpenStreetMap for each one.

Usage: python .claude/skills/revisar-farmacias/pharmacy_changes.py [data folder]

It reads `ciudad/farmacias.json` (the changes the weekly update noted) and
`manual/farmacias.json` (the `revisado` date). For each pharmacy that is new, removed or changed
after that date, it asks the OpenStreetMap API for its history and shows the tags that changed
between the previous version and the last one, with who and when. It prints JSON (one pharmacy
per line, with Spanish keys like the data) for a person or an agent to read. It only reads.
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path

CHANGE_KINDS = ("nuevas", "quitadas", "cambiadas")


class OpenStreetMap:
    """The history of the elements of the map."""

    API = "https://api.openstreetmap.org/api/0.6"
    SITE = "https://www.openstreetmap.org"

    def last_change(self, element: str) -> dict:
        """Who changed the element last, when, and which tags."""
        versions = self._history(element)
        last = versions[-1]
        previous = versions[-2] if len(versions) > 1 else {}
        return {
            "ultima_version": {
                "version": last.get("version"),
                "fecha": last.get("timestamp"),
                "usuario": last.get("user"),
                "changeset": f"{self.SITE}/changeset/{last.get('changeset')}",
                "borrada": last.get("visible") is False,
            },
            "etiquetas_cambiadas": changed_tags(previous.get("tags", {}), last.get("tags", {})),
        }

    def _history(self, element: str) -> list[dict]:
        request = urllib.request.Request(
            f"{self.API}/{element}/history.json",
            headers={"User-Agent": "Morlaco (revision de farmacias)"},
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read())["elements"]


class PendingPharmacies:
    """The pharmacy changes that nobody has reviewed yet."""

    def __init__(self, data: Path, osm: OpenStreetMap) -> None:
        self._metadata = self._read(data / "ciudad" / "farmacias.json").get("metadata", {})
        self._reviewed = self._read(data / "manual" / "farmacias.json")["revisado"]
        self._osm = osm

    def header(self) -> dict:
        return {"revisado": self._reviewed, "detenidas": self._metadata.get("detenidas")}

    def rows(self) -> Iterator[dict]:
        for change in self._metadata.get("cambios") or []:
            if change.get("fecha", "") <= self._reviewed:
                continue
            for kind in CHANGE_KINDS:
                for pharmacy in change.get(kind, []):
                    row = {"fecha": change["fecha"], "tipo": kind, **pharmacy}
                    yield row | self._osm_details(pharmacy["osm"])

    def _osm_details(self, element: str) -> dict:
        details = {"historial": f"{self._osm.SITE}/{element}/history"}
        try:
            return details | self._osm.last_change(element)
        except (urllib.error.URLError, TimeoutError, KeyError, IndexError) as error:
            return details | {"error": f"No se pudo leer el historial: {error}"}

    @staticmethod
    def _read(path: Path) -> dict:
        return json.loads(path.read_text(encoding="utf-8"))


def changed_tags(before: dict, after: dict) -> dict:
    return {
        key: {"antes": before.get(key), "despues": after.get(key)}
        for key in sorted(set(before) | set(after))
        if before.get(key) != after.get(key)
    }


def main() -> int:
    data = Path(sys.argv[1] if len(sys.argv) > 1 else "datos")
    pending = PendingPharmacies(data, OpenStreetMap())
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(pending.header(), ensure_ascii=False))
    for row in pending.rows():
        print(json.dumps(row, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
