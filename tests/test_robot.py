"""The jobs that run by themselves in GitHub (.github/workflows/)."""

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from morlaco.run_watch import watch
from morlaco.sources.registry import FROM_CUENCA

WORKFLOWS = sorted((Path(__file__).parent.parent / ".github" / "workflows").glob("*.yml"))
NOW = datetime(2026, 12, 10, 20, tzinfo=timezone.utc)


@pytest.mark.parametrize("file", WORKFLOWS, ids=lambda file: file.name)
def test_every_job_uses_fixed_versions_and_asks_for_its_own_permissions(file):
    text = file.read_text(encoding="utf-8")
    actions = re.findall(r"uses: (.+)", text)
    assert actions and all(re.search(r"@[0-9a-f]{40} # v\d", action) for action in actions)
    assert re.search(r"^permissions: \{\}$", text, re.MULTILINE)
    assert "ubuntu-latest" not in text


def _run(hours_ago, conclusion="success"):
    created = (NOW - timedelta(hours=hours_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"createdAt": created, "status": "completed", "conclusion": conclusion}


def test_a_full_update_that_runs_every_day_is_fine():
    assert watch([_run(12), _run(36)], NOW) == {"relaunch": False, "alarm": None}


def test_a_full_update_that_did_not_start_is_launched_and_then_reported():
    assert watch([_run(21)], NOW) == {"relaunch": True, "alarm": None}
    late = watch([_run(25)], NOW)
    assert late["relaunch"] and "desde el 2026-12-09 a las 14:00" in late["alarm"]


def test_one_that_runs_but_fails_is_reported_without_launching_it_again():
    result = watch([_run(2, "failure"), _run(26)], NOW)
    assert not result["relaunch"] and result["alarm"]
    assert watch([], NOW)["alarm"]


def test_github_skips_the_sources_downloaded_from_cuenca():
    text = (WORKFLOWS[0].parent / "update-data.yml").read_text(encoding="utf-8")
    assert f'sources="--skip {" ".join(FROM_CUENCA)}"' in text
