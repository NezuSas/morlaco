import json

import pytest

from morlaco import cli
from morlaco.sources import registry
from morlaco.sources.base import Source


def test_an_unknown_source_is_a_usage_error():
    with pytest.raises(SystemExit) as output:
        cli.main(["update", "inexistente"])
    assert output.value.code == 2


def test_the_water_notices_to_review_are_listed_one_per_line(tmp_path, capsys):
    (tmp_path / "agua").mkdir()
    (tmp_path / "manual").mkdir()
    notices = [{"enlace": "https://x/nueva"}, {"enlace": "https://x/descartada"}]
    (tmp_path / "agua" / "avisos.json").write_text(
        json.dumps({"avisos": notices}), encoding="utf-8"
    )
    (tmp_path / "manual" / "agua.json").write_text(
        json.dumps({"descartados": [{"enlace": "https://x/descartada"}]}), encoding="utf-8"
    )
    assert cli.main(["water-notices", "--data", str(tmp_path)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert [json.loads(line) for line in lines] == [{"enlace": "https://x/nueva"}]


def test_the_review_prints_a_task_list(tmp_path, capsys):
    assert cli.main(["review", "--data", str(tmp_path)]) == 0
    assert "- [ ] No hay turnos de farmacias publicados." in capsys.readouterr().out


def test_every_source_is_registered_under_its_public_key():
    sources = registry.create_sources()
    assert list(sources) == [
        "recoleccion", "luz", "buses", "parroquiales", "turnos", "calles", "movilidad",
        "farmacias", "tranvia", "agua", "cerca", "feriados", "parroquias",
        "lluvia",
    ]  # fmt: skip
    assert all(isinstance(source, Source) for source in sources.values())
