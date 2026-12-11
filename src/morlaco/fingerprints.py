"""The fingerprint of each data file: phones download again only what changed.

GitHub Pages gives every file a new date with each publication, so a phone that asks "did it
change?" is told yes for all of them. datos/huellas.json says what each one really contains.

Run it with `python -m morlaco fingerprints` after changing any file by hand.
"""

from __future__ import annotations

import hashlib

from morlaco.output import STATE_FILE, DataStore

FILE = "huellas.json"
_SUFFIXES = {".json", ".geojson"}
# Itself, and the state of the sources, which changes in every run.
_LEFT_OUT = {FILE, STATE_FILE}


def fingerprints(store: DataStore) -> dict[str, str]:
    """{path inside datos/: SHA-256 of its bytes, in hexadecimal}."""
    return {
        path: hashlib.sha256(file.read_bytes()).hexdigest()
        for path, file in sorted(
            (file.relative_to(store.root).as_posix(), file)
            for file in store.root.rglob("*")
            if file.suffix in _SUFFIXES
        )
        if path not in _LEFT_OUT
    }


def write(store: DataStore) -> None:
    store.write(FILE, fingerprints(store))
