"""What GitHub Pages publishes (_config.yml) and what it does not."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLISHED = {"datos", "web", "index.html", "sitemap.xml"}


def _excluded():
    config = (ROOT / "_config.yml").read_text(encoding="utf-8")
    return re.findall(r"^  - (\S+)$", config, re.MULTILINE)


def _files():
    listed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT, capture_output=True, encoding="utf-8", check=True,
    )  # fmt: skip
    return listed.stdout.splitlines()


def _is_excluded(path):
    return any(path == item or path.startswith(item) for item in _excluded())


def test_everything_in_the_repository_is_either_website_or_excluded():
    # Jekyll leaves out by itself what begins with "." or "_".
    loose = {path.split("/")[0] for path in _files()} - PUBLISHED
    assert [name for name in loose if name[0] not in "._" and not _is_excluded(name)] == []


def test_the_data_and_the_pages_are_published():
    left_out = [
        path
        for path in _files()
        if path.split("/")[0] in PUBLISHED and (_is_excluded(path) or re.search(r"(^|/)[._]", path))
    ]
    assert set(left_out) <= {"web/package.json"}


def test_the_main_address_leads_to_the_home_page():
    page = (ROOT / "index.html").read_text(encoding="utf-8")
    assert 'content="0; url=web/"' in page and (ROOT / "web" / "index.html").exists()


def test_no_unfinished_page_is_published():
    for path in (ROOT / "web").rglob("*.html"):
        name = path.relative_to(ROOT).as_posix()
        if not _is_excluded(name):
            assert not re.search(r"\[[A-Z]{4,}\]", path.read_text(encoding="utf-8")), name
