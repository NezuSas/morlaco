"""Is there anything to publish after `morlaco update`?

The sources write the same file when their data does not change, so it is enough to look at
which files of datos/ changed. estado.json always changes (it carries the time of each
update), so it only counts when a source went from working to failing or the other way
round, or when publishing is requested anyway (the weekly review, which puts on record that
the data was reviewed even if it did not change).
"""

from __future__ import annotations

import json
import subprocess
from collections.abc import Iterable
from datetime import date
from functools import cached_property
from pathlib import Path

from morlaco.output import STATE_FILE, DataReader

# What the update also generates outside datos/: the pages for search engines.
GENERATED = ("../web/info", "../sitemap.xml")


class GitRepository:
    """What git says about the files, as seen from one folder of the repository."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def changed_paths(self, *paths: str) -> list[str]:
        """Changed or new files under those paths, relative to the root of the repository."""
        status = self._run(
            "status", "--porcelain", "--untracked-files=all", "--", *paths, check=True
        ).stdout
        # A line is "XY path" or, for a renamed file, "XY old -> new".
        return [line[3:].strip().strip('"').split(" -> ")[-1] for line in status.splitlines()]

    def prefix(self) -> str:
        """The path of the folder inside the repository ("datos/")."""
        return self._run("rev-parse", "--show-prefix", check=True).stdout.strip()

    def committed_text(self, path: str) -> str | None:
        """The content of a file of the folder in the last commit, or None if it is not there."""
        result = self._run("show", f"HEAD:./{path}")
        return result.stdout if result.returncode == 0 else None

    def _run(self, *arguments: str, check: bool = False) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", *arguments],
            cwd=self._folder,
            capture_output=True,
            encoding="utf-8",
            check=check,
        )


class PublishDecision:
    """Decides whether the data folder has something to publish, and with which message."""

    def __init__(self, reader: DataReader, git: GitRepository) -> None:
        self._reader = reader
        self._git = git

    @cached_property
    def files(self) -> list[str]:
        """Paths, relative to datos/, of what git sees as changed or new, without estado.json."""
        prefix = self._git.prefix()
        folder = prefix.rstrip("/")
        parent = folder.rsplit("/", 1)[0] + "/" if "/" in folder else ""
        relative_paths = [
            path.removeprefix(prefix)
            if path.startswith(prefix)
            else "../" + path.removeprefix(parent)
            for path in self._git.changed_paths(".", *GENERATED)
        ]
        return sorted(path for path in relative_paths if path != STATE_FILE)

    def is_needed(self, always: bool = False) -> bool:
        committed = self._git.committed_text(STATE_FILE)
        state_before = json.loads(committed) if committed is not None else {}
        return should_publish(self.files, state_before, self._state, always)

    def message(self, today: date) -> str:
        return commit_message(self.files, self._state, today)

    @cached_property
    def _state(self) -> dict:
        return self._reader.find_json(STATE_FILE)


def _health(state: dict) -> dict[str, tuple[bool, str | None, list[str]]]:
    return {
        name: (bool(entry.get("ok")), entry.get("error"), sorted(entry.get("incompleto", {})))
        for name, entry in state.items()
    }


def sources_of(files: Iterable[str], state: dict) -> list[str]:
    """The sources that wrote any of those files."""
    files = set(files)
    return sorted(name for name, entry in state.items() if files & set(entry.get("archivos", [])))


def should_publish(
    files: list[str], state_before: dict, state_now: dict, always: bool = False
) -> bool:
    return always or bool(files) or _health(state_before) != _health(state_now)


def commit_message(files: list[str], state: dict, today: date) -> str:
    """The title says which sources changed and the body carries the summary of each one."""
    changed = sources_of(files, state)
    failing = sorted(name for name, entry in state.items() if not entry.get("ok"))
    if changed:
        title = f"Datos al día ({today.isoformat()}): {', '.join(changed)}"
    elif any(path.startswith("../") for path in files):
        title = f"Páginas al día ({today.isoformat()})"
    else:
        title = f"Datos revisados ({today.isoformat()}): sin cambios"
    body = []
    for name in changed:
        summary = json.dumps(state[name].get("resumen", {}), ensure_ascii=False)
        body.append(f"- {name}: {summary}")
    for name in failing:
        body.append(f"- {name} falló: {state[name].get('error', 'error desconocido')}")
    return title + ("\n\n" + "\n".join(body) if body else "") + "\n"
