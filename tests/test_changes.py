import json
import subprocess
from datetime import date

from morlaco import changes, cli
from morlaco.output import DataReader

STATE = {
    "luz": {"ok": True, "archivos": ["luz/suspensiones.json"], "resumen": {"cortes": 3}},
    "farmacias": {"ok": True, "archivos": ["farmacias/turnos.json"], "resumen": {"semanas": 4}},
}


def test_the_time_in_the_state_alone_is_not_a_change():
    now = json.loads(json.dumps(STATE))
    now["luz"]["actualizado"] = "2026-11-11T11:00:00+00:00"
    assert not changes.should_publish([], STATE, now)
    assert changes.should_publish([], STATE, now, always=True)
    assert changes.should_publish(["luz/suspensiones.json"], STATE, now)


def test_a_source_that_starts_failing_is_a_change():
    now = json.loads(json.dumps(STATE))
    now["luz"].update(ok=False, error="URLError: sin red")
    assert changes.should_publish([], STATE, now)


def test_commit_message():
    state = json.loads(json.dumps(STATE))
    state["luz"].update(ok=False, error="URLError: sin red")
    message = changes.commit_message(["farmacias/turnos.json"], state, date(2026, 12, 1))
    assert message == (
        "Datos al día (2026-12-01): farmacias\n\n"
        '- farmacias: {"semanas": 4}\n'
        "- luz falló: URLError: sin red\n"
    )
    assert changes.commit_message([], STATE, date(2026, 12, 7)) == (
        "Datos revisados (2026-12-07): sin cambios\n"
    )


class FakeGit:
    """A git repository made up of what each question answers."""

    def __init__(self, changed, prefix="datos/", committed=None):
        self._changed, self._prefix, self._committed = changed, prefix, committed

    def changed_paths(self, *paths):
        return self._changed

    def prefix(self):
        return self._prefix

    def committed_text(self, path):
        return self._committed


def test_changed_paths_are_relative_to_the_data_folder(tmp_path):
    changed = ["web/info/index.html", "datos/luz/suspensiones.json", "datos/estado.json"]
    reader = DataReader(tmp_path)
    assert changes.PublishDecision(reader, FakeGit(changed)).files == [
        "../web/info/index.html",
        "luz/suspensiones.json",
    ]


def test_with_nothing_committed_any_source_is_a_change(tmp_path):
    (tmp_path / "estado.json").write_text(json.dumps(STATE), encoding="utf-8")
    decision = changes.PublishDecision(DataReader(tmp_path), FakeGit([]))
    assert decision.is_needed()
    same = changes.PublishDecision(DataReader(tmp_path), FakeGit([], committed=json.dumps(STATE)))
    assert not same.is_needed()
    assert same.is_needed(always=True)


def _git(*args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def test_the_commit_title_when_only_the_pages_change():
    message = changes.commit_message(["../web/info/index.html"], {}, date(2026, 11, 10))
    assert message.splitlines()[0] == "Páginas al día (2026-11-10)"


def test_publish_decision_with_git(tmp_path, capsys):
    data = tmp_path / "datos"
    (data / "luz").mkdir(parents=True)
    (data / "luz" / "suspensiones.json").write_text("{}", encoding="utf-8")
    (data / "estado.json").write_text(json.dumps(STATE), encoding="utf-8")
    _git("init", "-q", cwd=tmp_path)
    _git("add", "-A", cwd=tmp_path)
    _git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x", cwd=tmp_path)

    # Only the time of the last update changed: nothing to publish.
    now = json.loads(json.dumps(STATE))
    now["luz"]["actualizado"] = "2026-11-11T11:00:00+00:00"
    (data / "estado.json").write_text(json.dumps(now), encoding="utf-8")
    decision = changes.PublishDecision(DataReader(data), changes.GitRepository(data))
    assert decision.files == []
    assert cli.main(["changes", "--data", str(data)]) == 0
    assert capsys.readouterr().out.strip() == "no"

    # A data file changed: it is published, with its message.
    (data / "luz" / "suspensiones.json").write_text('{"a": 1}', encoding="utf-8")
    message = tmp_path / "message.txt"
    cli.main(["changes", "--data", str(data), "--message", str(message)])
    assert capsys.readouterr().out.strip() == "yes"
    assert message.read_text(encoding="utf-8").startswith("Datos al día (")
    assert message.read_text(encoding="utf-8").splitlines()[0].endswith("): luz")
