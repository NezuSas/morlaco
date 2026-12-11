"""Fails if any data file cannot be read, so that a bad merge is never published."""

import json
from pathlib import Path

for file in Path("datos").rglob("*"):
    if file.suffix in {".json", ".geojson"}:
        json.loads(file.read_text(encoding="utf-8"))
