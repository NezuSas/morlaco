"""Is the daily update still running? GitHub does not promise to run what is scheduled: it may
start hours late, or not at all, and nobody would notice.

The press run, which comes out several times a day, asks this: it reads from standard input
what `gh run list --json createdAt,status,conclusion` writes and answers in JSON whether the
full update has to be launched again and what to tell people (or null).
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from typing import Any

RELAUNCH_AFTER = timedelta(hours=20)  # without a run that even started
ALARM_AFTER = timedelta(hours=24)  # without one that ended well
CUENCA = timezone(timedelta(hours=-5))


def watch(runs: list[dict[str, Any]], now: datetime) -> dict[str, Any]:
    """{"relaunch": bool, "alarm": text or None}."""
    last = _latest(runs)
    last_good = _latest([run for run in runs if run["conclusion"] == "success"])
    alarm = None
    if last_good is None or now - last_good >= ALARM_AFTER:
        since = (
            f"desde el {last_good.astimezone(CUENCA):%Y-%m-%d a las %H:%M}"
            if last_good
            else "y no se ve ninguna que haya salido bien"
        )
        alarm = (
            f"La actualización completa de los datos no sale bien {since}. Mira en la pestaña "
            "Actions, en «Update data», si no corrió o si falló, y lánzala con «Run workflow»."
        )
    return {"relaunch": last is None or now - last >= RELAUNCH_AFTER, "alarm": alarm}


def _latest(runs: list[dict[str, Any]]) -> datetime | None:
    times = [datetime.fromisoformat(run["createdAt"].replace("Z", "+00:00")) for run in runs]
    return max(times, default=None)


if __name__ == "__main__":
    json.dump(watch(json.load(sys.stdin), datetime.now(timezone.utc)), sys.stdout)
