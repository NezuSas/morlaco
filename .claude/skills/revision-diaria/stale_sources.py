"""Lists the Morlaco sources that have gone more than N days without good data.

Usage: python .claude/skills/revision-diaria/stale_sources.py [estado.json] [days]

It reads `datos/estado.json` (by default the one on `origin/main`, with `git show`, so it does
not depend on the working folder; `-` means the same) and, for each source with `ok: false`,
looks at the date of its last good data (`actualizado`). If that is over N days ago (3 by
default), it prints it as JSON, one per line, with Spanish keys like the data. It prints nothing
when all is well.
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

SECONDS_PER_DAY = 86400


class SourceStatus:
    """When each source last gave good data."""

    def __init__(self, entries: dict) -> None:
        self._entries = entries

    @classmethod
    def from_file(cls, path: str) -> SourceStatus:
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    @classmethod
    def from_main(cls) -> SourceStatus:
        command = ["git", "show", "origin/main:datos/estado.json"]
        output = subprocess.run(command, check=True, capture_output=True).stdout
        return cls(json.loads(output.decode("utf-8")))

    def stale(self, max_days: float, now: datetime) -> list[dict]:
        """The failing sources without good data for over `max_days`."""
        rows = []
        for name, entry in sorted(self._entries.items()):
            if not isinstance(entry, dict) or entry.get("ok", True):
                continue
            updated = entry.get("actualizado")
            days = self._days_since(updated, now) if updated else None
            if days is None or days > max_days:
                rows.append(
                    {
                        "fuente": name,
                        "ultimo_dato_bueno": updated,
                        "dias_sin_dato": days if days is None else round(days, 1),
                        "ultimo_intento": entry.get("ultimo_intento"),
                        "error": entry.get("error"),
                    }
                )
        return rows

    @staticmethod
    def _days_since(moment: str, now: datetime) -> float:
        return (now - datetime.fromisoformat(moment)).total_seconds() / SECONDS_PER_DAY


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "-" else None
    max_days = float(sys.argv[2]) if len(sys.argv) > 2 else 3
    status = SourceStatus.from_file(path) if path else SourceStatus.from_main()
    sys.stdout.reconfigure(encoding="utf-8")
    for row in status.stale(max_days, datetime.now(timezone.utc)):
        print(json.dumps(row, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
