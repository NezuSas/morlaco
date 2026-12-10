"""Reading and writing the data files.

The files do not carry the date they were generated on (only estado.json does), so when
the data of a source does not change, neither does its file and git shows no differences.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

STATE_FILE = "estado.json"


def _json(obj: Any, **options: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, **options)


def to_text(obj: Any) -> str:
    """Readable JSON. A FeatureCollection is written with one feature per line."""
    if isinstance(obj, dict) and obj.get("type") == "FeatureCollection":
        header = {k: v for k, v in obj.items() if k != "features"}
        body = _json(header, indent=2)[:-2]  # without the closing "\n}"
        features = ",\n".join("    " + _json(f, separators=(",", ":")) for f in obj["features"])
        return f'{body},\n  "features": [\n{features}\n  ]\n}}\n'
    return _json(obj, indent=2) + "\n"


class DataReader:
    """Reads the files of a data folder (datos/) by their path inside it."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def exists(self, path: str) -> bool:
        return (self.root / path).exists()

    def read_json(self, path: str) -> Any:
        """The content of a JSON file that must be there and be valid."""
        return json.loads((self.root / path).read_text(encoding="utf-8"))

    def find_json(self, path: str) -> dict[str, Any]:
        """The content of a JSON file, or an empty dict when it is missing or broken."""
        try:
            return self.read_json(path)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def find_bytes(self, path: str) -> bytes | None:
        try:
            return (self.root / path).read_bytes()
        except FileNotFoundError:
            return None


class DataStore(DataReader):
    """Reads and also writes the files of a data folder."""

    def write(self, path: str, content: Any) -> None:
        """A text is written as is (with its line breaks, e.g. the CRLF of an .ics), bytes as
        binary (e.g. the GTFS ZIP) and anything else as JSON."""
        destination = self.root / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            destination.write_bytes(content)
        elif isinstance(content, str):
            destination.write_text(content, encoding="utf-8", newline="")
        else:
            destination.write_text(to_text(content), encoding="utf-8", newline="\n")
