import json
import urllib.error
from datetime import date

import pytest

from morlaco import updater
from morlaco.common import SourceResult
from morlaco.output import DataStore
from morlaco.sources.base import Source
from morlaco.updater import DerivedFiles, SourceUpdater


class FakeSource(Source):
    """A source that returns, or raises, each of these results in turn (the last one repeats)."""

    key = "fake"

    def __init__(self, *results):
        super().__init__()
        self._results = list(results)
        self.calls = 0

    def fetch(self):
        result = self._results[min(self.calls, len(self._results) - 1)]
        self.calls += 1
        if isinstance(result, Exception):
            raise result
        return result


GOOD = SourceResult(files={"ok/datos.json": {"valor": 1}}, summary={"filas": 1})


@pytest.fixture
def pauses():
    """The pauses before retrying, noted instead of really waiting."""
    return []


@pytest.fixture
def update(tmp_path, pauses):
    """Update all the given sources, in order, and say whether they all went well."""

    def run(guards=None, **sources):
        source_updater = SourceUpdater(
            sources, DataStore(tmp_path), guards=guards, sleep=pauses.append
        )
        return source_updater.update(list(sources))

    return run


@pytest.fixture
def state(tmp_path):
    return lambda: json.loads((tmp_path / "estado.json").read_text(encoding="utf-8"))


def test_a_failure_does_not_stop_the_others_and_stays_in_the_state(update, state, tmp_path, capsys):
    assert not update(rota=FakeSource(ConnectionError("sin red")), ok=FakeSource(GOOD))

    assert json.loads((tmp_path / "ok" / "datos.json").read_text(encoding="utf-8")) == {"valor": 1}
    assert state()["ok"]["ok"] is True
    assert state()["ok"]["resumen"] == {"filas": 1}
    assert state()["rota"]["ok"] is False
    assert state()["rota"]["error"] == "ConnectionError: sin red"
    assert "[error] rota" in capsys.readouterr().err


def test_a_network_failure_is_retried_at_the_end(update, state, pauses, capsys):
    flaky = FakeSource(
        urllib.error.URLError("[Errno -3] Temporary failure in name resolution"), GOOD
    )
    assert update(red=flaky, ok=FakeSource(GOOD))
    assert pauses == [updater.RETRY_WAIT] and flaky.calls == 2
    assert state()["red"]["ok"] is True and "error" not in state()["red"]
    assert "[reintento] red" in capsys.readouterr().err


def test_errors_that_are_not_from_the_network_are_not_retried(update, pauses):
    sources = {
        "mal": FakeSource(ValueError("el PDF cambió de formato")),
        "404": FakeSource(urllib.error.HTTPError("https://x", 404, "Not Found", {}, None)),
    }
    assert not update(**sources)
    assert pauses == []


def test_a_failure_keeps_the_last_good_update(update, state):
    update(x=FakeSource(GOOD))
    before = state()["x"]["actualizado"]

    assert not update(x=FakeSource(ConnectionError("sin red")))
    assert state()["x"]["actualizado"] == before
    assert state()["x"]["ok"] is False


def test_texts_are_written_as_is_with_crlf(update, tmp_path):
    calendar = SourceResult(files={"cal/zona.ics": "BEGIN:VCALENDAR\r\nEND:VCALENDAR\r\n"})
    assert update(t=FakeSource(calendar))
    assert (tmp_path / "cal" / "zona.ics").read_bytes() == b"BEGIN:VCALENDAR\r\nEND:VCALENDAR\r\n"


def test_returns_whether_everything_went_well(update):
    assert update(x=FakeSource(GOOD))


def test_a_guard_decides_what_is_published_of_a_file(update, tmp_path):
    guards = {"ok/datos.json": lambda content: {**content, "revisado": True}}
    assert update(guards=guards, x=FakeSource(GOOD))
    written = json.loads((tmp_path / "ok" / "datos.json").read_text(encoding="utf-8"))
    assert written == {"valor": 1, "revisado": True}


def test_derived_files_are_rebuilt_without_the_hand_kept_data(tmp_path):
    DerivedFiles(DataStore(tmp_path), date(2026, 12, 9)).rebuild()
    assert sorted(path.name for path in tmp_path.iterdir()) == ["huellas.json", "indice.json"]


def test_derived_files_include_the_calendars_of_the_hand_kept_data(tmp_path):
    store = DataStore(tmp_path)
    store.write("manual/agua.json", {"cortes": []})
    store.write("manual/feriados.json", {"dias": [{"fecha": "2026-12-25", "es": "Navidad"}]})
    DerivedFiles(store, date(2026, 12, 9)).rebuild()
    assert store.exists("agua/cortes.ics")
    assert "Navidad" in (tmp_path / "feriados" / "feriados.ics").read_text(encoding="utf-8")


def _entry(tmp_path):
    return json.loads((tmp_path / "estado.json").read_text(encoding="utf-8"))["x"]


def test_what_did_not_come_is_noted_with_the_day_it_started(tmp_path):
    partial = SourceResult(files={}, summary={}, warnings={"ide": "No responde"})
    store = DataStore(tmp_path)
    store.write("estado.json", {"x": {"ok": True, "incompleto": {"ide": {"desde": "2026-11-01"}}}})
    assert SourceUpdater({"x": FakeSource(partial)}, store).update(["x"])
    noted = _entry(tmp_path)["incompleto"]["ide"]
    assert noted == {"desde": "2026-11-01", "motivo": "No responde"}
    SourceUpdater({"x": FakeSource(GOOD)}, store).update(["x"])
    assert "incompleto" not in _entry(tmp_path)


def test_a_source_is_published_whole_or_not_at_all(update, tmp_path):
    two = SourceResult(files={"a.json": {}, "b.json": {}}, summary={})

    def broken(_):
        raise ValueError("mal")

    assert not update(guards={"b.json": broken}, x=FakeSource(two))
    assert not (tmp_path / "a.json").exists()
    assert _entry(tmp_path)["ok"] is False


def test_a_derived_file_that_fails_does_not_stop_the_others(tmp_path):
    store = DataStore(tmp_path)
    store.write("manual/agua.json", {"cortes": [{"roto": True}]})
    assert DerivedFiles(store, date(2026, 12, 9)).rebuild() is False
    assert store.exists("indice.json") and store.exists("huellas.json")
