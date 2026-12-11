"""Updating the data: runs the sources and rebuilds what is derived from their files."""

from __future__ import annotations

import json
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime, timezone
from typing import Any

from morlaco import calendars, catalog, fingerprints, network
from morlaco.output import STATE_FILE, DataStore
from morlaco.pages import SiteBuilder
from morlaco.sources.base import Source

# A source that fails because of the network is tried again at the end, after this pause
# (seconds): a server down for a couple of minutes must not leave the day without data.
RETRY_WAIT = 120

# Reviews the content of a file before it is published and returns what to publish instead.
Guard = Callable[[Any], Any]
# Raises an error if what a source brought must not be published.
Gate = Callable[[str, Mapping[str, Any]], None]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SourceUpdater:
    """Runs the sources, writes their files and notes in estado.json how each one went.

    A failure in one source does not stop the others, and the ones that fail because of the
    network get a second chance at the end. For each source, estado.json keeps the time of
    its last good update and the last error, if any.
    """

    def __init__(
        self,
        sources: Mapping[str, Source],
        store: DataStore,
        *,
        guards: Mapping[str, Guard] | None = None,
        gate: Gate | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], datetime] = utc_now,
        retry_wait: float = RETRY_WAIT,
    ) -> None:
        self._sources = sources
        self._store = store
        self._guards = guards or {}
        self._gate = gate
        self._sleep = sleep
        self._clock = clock
        self._retry_wait = retry_wait

    def update(self, names: Sequence[str]) -> bool:
        """Update the given sources. Returns whether all of them went well."""
        state = self._store.find_json(STATE_FILE)
        errors = self._run(names, state)
        retries = [name for name, error in errors.items() if network.is_network_error(error)]
        if retries:
            wait = self._retry_wait
            print(f"[reintento] {', '.join(retries)} en {wait:g} s", file=sys.stderr)
            self._sleep(wait)
            lasting = {name: error for name, error in errors.items() if name not in retries}
            errors = {**lasting, **self._run(retries, state)}
        for name, error in errors.items():
            state[name] = {
                **state.get(name, {}),
                "ok": False,
                "ultimo_intento": self._timestamp(),
                "error": f"{type(error).__name__}: {error}",
            }
        self._store.write(STATE_FILE, dict(sorted(state.items())))
        return not errors

    def _run(self, names: Sequence[str], state: dict[str, Any]) -> dict[str, Exception]:
        """Run each source, noting the good ones in the state. Returns the errors."""
        return {name: error for name in names if (error := self._attempt(name, state))}

    def _attempt(self, name: str, state: dict[str, Any]) -> Exception | None:
        try:
            result = self._sources[name].fetch()
            if self._gate:
                self._gate(name, result.files)
            # All of them before writing any: a source is published whole or not at all.
            files = {
                path: self._guards[path](content) if path in self._guards else content
                for path, content in result.files.items()
            }
        except Exception as error:  # report it and go on with the next source
            print(f"[error] {name}: {type(error).__name__}: {error}", file=sys.stderr)
            return error
        for path, content in files.items():
            self._store.write(path, content)
        incomplete = self._incomplete(state.get(name, {}), result.warnings)
        state[name] = {
            "ok": True,
            "actualizado": self._timestamp(),
            "archivos": sorted(result.files),
            "resumen": result.summary,
            **({"incompleto": incomplete} if incomplete else {}),
        }
        print(f"[ok] {name}: {json.dumps(result.summary, ensure_ascii=False)}")
        return None

    def _incomplete(self, before: dict[str, Any], warnings: Mapping[str, str]) -> dict[str, Any]:
        """What did not come, and since when: the date stays while it keeps failing."""
        known = before.get("incompleto", {})
        return {
            part: {
                "desde": known.get(part, {}).get("desde", self._timestamp()[:10]),
                "motivo": reason,
            }
            for part, reason in warnings.items()
        }

    def _timestamp(self) -> str:
        return self._clock().replace(microsecond=0).isoformat()


class DerivedFiles:
    """The files made from other data files; they are rebuilt on every update."""

    def __init__(self, store: DataStore, today: date) -> None:
        self._store = store
        self._today = today

    def rebuild(self) -> bool:
        """Rebuild them all. Returns whether it went well: one that fails stops neither the
        others nor the publication of the data, and its last good version stays."""
        good = True
        for build in (
            self._write_calendars,
            self._write_catalogue,
            self._write_pages,
            self._write_fingerprints,  # the last one: it looks at the others
        ):
            try:
                build()
            except Exception as error:
                good = False
                print(f"[error] {build.__name__}: {type(error).__name__}: {error}", file=sys.stderr)
        return good

    def _write_fingerprints(self) -> None:
        fingerprints.write(self._store)

    def _write_catalogue(self) -> None:
        # The catalogue has no dates: it only changes when the description of the data does.
        self._store.write(catalog.FILE, catalog.index())

    def _write_calendars(self) -> None:
        """The calendars of what is noted down by hand: water cuts and days off."""
        if self._store.exists("manual/agua.json"):
            water = self._store.read_json("manual/agua.json")
            self._store.write(calendars.WATER_FILE, calendars.water_calendar(water))
        if self._store.exists("manual/feriados.json"):
            holidays = self._store.read_json("manual/feriados.json")
            self._store.write(calendars.HOLIDAYS_FILE, calendars.holiday_calendar(holidays))

    def _write_pages(self) -> None:
        """The pages for search engines live in web/, next to datos/ (real repository only)."""
        web = self._store.root.resolve().parent / "web"
        if (web / "index.html").exists():
            SiteBuilder(self._store, self._today).write(web)
