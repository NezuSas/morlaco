"""Watches over the list of all the pharmacies (from OpenStreetMap) before publishing it.

Anyone can edit OpenStreetMap, so every week the new list is compared with the published
one:

- What changed (pharmacies added, removed or with another name, opening hours or phone) is
  noted in `metadata.cambios`, and the daily review puts it in the GitHub notice, with the
  link to each one in OpenStreetMap, until someone reviews it: if something is false, it is
  undone there.
- If more than `LIMIT` new pharmacies arrive in a week, or more than `LIMIT` are removed,
  that is not published: it may be an attack or a big mistake. They are kept in
  `metadata.detenidas`, and that part of the list stays as it was until someone reviews it.

Whatever is older than the `revisado` date of `datos/manual/farmacias.json` counts as
reviewed: with today's date there, what was held is published in the next run and the
changes are no longer reported.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from morlaco.common import parse_date
from morlaco.output import DataReader

Pharmacy = dict[str, Any]

LIMIT = 20  # more additions or removals than this in a week are held until reviewed
FIELDS = ("nombre", "horario", "telefono", "direccion")
OSM = "https://www.openstreetmap.org"
NAMES_SHOWN = 8  # pharmacies named in each part of the notice


class PharmacyWatch:
    """The watch, over the files of a data folder."""

    FILE = "ciudad/farmacias.json"
    MANUAL_FILE = "manual/farmacias.json"

    def __init__(self, reader: DataReader, today: date) -> None:
        self._reader = reader
        self._today = today

    def guard(self, new_list: dict[str, Any]) -> dict[str, Any]:
        """What to publish instead of the new list just downloaded."""
        previous = self._reader.find_json(self.FILE) or None
        return combine(new_list, previous, self._reviewed(), self._today)

    def pending(self) -> list[str]:
        """What someone has to review in the published list."""
        return pending(self._reader.find_json(self.FILE), self._reviewed())

    def _reviewed(self) -> date | None:
        return parse_date(self._reader.find_json(self.MANUAL_FILE).get("revisado"))


def link(pharmacy: Pharmacy) -> str:
    """The pharmacy in OpenStreetMap, with its history (who changed it and when)."""
    return f"{OSM}/{pharmacy['osm']}/history"


def _by_id(pharmacies: list[Pharmacy]) -> dict[str, Pharmacy]:
    return {pharmacy["osm"]: pharmacy for pharmacy in pharmacies if pharmacy.get("osm")}


def _summary(pharmacy: Pharmacy) -> dict[str, Any]:
    return {"osm": pharmacy["osm"], "nombre": pharmacy.get("nombre")}


def _edited(before: dict[str, Pharmacy], now: dict[str, Pharmacy]) -> list[dict[str, Any]]:
    """The pharmacies in both lists whose details changed, with the names of those fields."""
    edited = []
    for osm, pharmacy in now.items():
        if osm not in before:
            continue
        fields = [f for f in FIELDS if before[osm].get(f) != pharmacy.get(f)]
        if fields:
            edited.append({**_summary(pharmacy), "campos": fields})
    return edited


def _unreviewed_changes(
    metadata: dict[str, Any], reviewed: date | None, default: date
) -> list[dict[str, Any]]:
    """The noted changes after the last review; `default` is the date of an undated one."""
    return [
        change
        for change in metadata.get("cambios") or []
        if reviewed is None or (parse_date(change.get("fecha")) or default) > reviewed
    ]


def combine(
    new_list: dict[str, Any],
    previous: dict[str, Any] | None,
    reviewed: date | None,
    today: date,
) -> dict[str, Any]:
    """The list to publish: the new one, except what the limit holds, with the changes noted
    in its metadata. With no previous list (the first time), it is published as is."""
    if not previous or not previous.get("farmacias"):
        return new_list
    previous_metadata = previous.get("metadata", {})
    before = _by_id(previous["farmacias"])
    now = _by_id(new_list["farmacias"])
    added = [pharmacy for osm, pharmacy in now.items() if osm not in before]
    removed = [pharmacy for osm, pharmacy in before.items() if osm not in now]

    # The limit: what comes all at once is held, unless someone has already reviewed it
    # (reviewed on the day it was held, or later).
    previously_held = previous_metadata.get("detenidas") or {}
    held_since = parse_date(previously_held.get("desde")) or today
    accepted = reviewed is not None and reviewed >= held_since
    hold_added = len(added) > LIMIT and not accepted
    hold_removed = len(removed) > LIMIT and not accepted

    published = [
        pharmacy
        for pharmacy in new_list["farmacias"]
        if not (hold_added and pharmacy["osm"] not in before)
    ]
    if hold_removed:
        published += removed

    # The changes pile up until someone reviews them: if two weeks go by without a look, the
    # first one is not lost. What is held is not noted here (it goes in "detenidas").
    changes = _unreviewed_changes(previous_metadata, reviewed, default=today)
    # What was held and someone accepted is already reviewed: it is not reported again.
    already_reviewed = accepted and bool(previously_held)
    batch = {
        "nuevas": [] if hold_added or already_reviewed else [_summary(p) for p in added],
        "quitadas": [] if hold_removed or already_reviewed else [_summary(p) for p in removed],
        "cambiadas": _edited(before, now),
    }
    if any(batch.values()):
        changes.append({"fecha": today.isoformat(), **batch})

    metadata = {**new_list["metadata"], "cambios": changes}
    if hold_added or hold_removed:
        metadata["detenidas"] = {
            "desde": held_since.isoformat(),
            "nuevas": len(added) if hold_added else 0,
            "quitadas": len(removed) if hold_removed else 0,
        }
    return {
        "metadata": metadata,
        "farmacias": sorted(published, key=lambda p: (p["nombre"] or "~", p["lat"], p["lon"])),
    }


HOW_TO_REVIEW = (
    "Si todo está bien, pon la fecha de hoy en `revisado` de `datos/manual/farmacias.json`."
)


def pending(published: dict[str, Any] | None, reviewed: date | None) -> list[str]:
    """The points of the review notice: what is held and the changes nobody has reviewed."""
    if not published:
        return []
    metadata = published.get("metadata", {})
    points = []
    held = metadata.get("detenidas")
    # Once accepted, it is published in the next weekly update: no need to report it again.
    accepted = (
        held and reviewed is not None and reviewed >= (parse_date(held.get("desde")) or reviewed)
    )
    if held and not accepted:
        points.append(_held_point(held))
    changes = _unreviewed_changes(metadata, reviewed, default=reviewed or date.min)
    if changes:
        points.append(_changes_point(changes))
    return points


def _held_point(held: dict[str, Any]) -> str:
    parts = []
    if held.get("nuevas"):
        parts.append(f"{held['nuevas']} farmacias nuevas")
    if held.get("quitadas"):
        parts.append(f"{held['quitadas']} farmacias quitadas")
    return (
        f"OpenStreetMap trae de golpe {' y '.join(parts)} (más de {LIMIT} en una semana): "
        f"no se publican desde el {held['desde']}. Mira los últimos cambios en "
        f"{OSM}/history#map=13/-2.9/-79.0 y deshaz lo que sea falso. {HOW_TO_REVIEW}"
    )


def _changes_point(changes: list[dict[str, Any]]) -> str:
    parts = []
    for key, singular, plural in (
        ("nuevas", "nueva", "nuevas"),
        ("quitadas", "quitada", "quitadas"),
        ("cambiadas", "con cambios", "con cambios"),
    ):
        pharmacies = [pharmacy for change in changes for pharmacy in change.get(key, [])]
        if pharmacies:
            label = singular if len(pharmacies) == 1 else plural
            parts.append(f"{len(pharmacies)} {label}: {_links(pharmacies)}")
    start = min(change["fecha"] for change in changes)
    return (
        f"Cambiaron farmacias en OpenStreetMap desde el {start}: {'; '.join(parts)}. "
        "Ya salen en la página; si alguna es falsa, deshazla en OpenStreetMap. "
        f"{HOW_TO_REVIEW}"
    )


def _links(pharmacies: list[Pharmacy]) -> str:
    links = [f"[{p.get('nombre') or 'sin nombre'}]({link(p)})" for p in pharmacies[:NAMES_SHOWN]]
    more = len(pharmacies) - len(links)
    return ", ".join(links) + (f" y {more} más" if more > 0 else "")
