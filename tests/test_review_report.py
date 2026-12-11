import json
from datetime import date

from test_gtfs import LINES, ROUTES, STOPS

from morlaco import gtfs
from morlaco.output import DataReader
from morlaco.review_report import DataReviewer, Finding, is_tolerated_failure, report


def _review(folder, today, validation=None):
    return DataReviewer(DataReader(folder), today, validation).review()


def _write(folder, path, data):
    file = folder / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(data), encoding="utf-8")


def _data(folder, *, shifts_end="2026-11-28", notice_end="2026-11-25", reviewed="2026-11-10"):
    files, _ = gtfs.build(ROUTES, LINES, STOPS)
    (folder / "gtfs").mkdir(parents=True, exist_ok=True)
    (folder / "gtfs" / "cuenca-buses.zip").write_bytes(gtfs.to_zip(files))
    _write(folder, "estado.json", {"luz": {"ok": True, "actualizado": "2026-11-10T12:00:00+00:00"}})
    _write(
        folder,
        "farmacias/turnos.json",
        {"turnos": [{"inicio": "2026-11-21", "fin": shifts_end}]},
    )
    _write(
        folder,
        "manual/transporte.json",
        {
            "metadata": {"revisado": reviewed},
            "avisos": [
                {"lineas": ["11", "11B"], "hasta": notice_end},
                {"lineas": ["1"], "hasta": "2027-03-31"},
                {"lineas": ["5"], "hasta": "2027-03-31"},
            ],
        },
    )
    _write(
        folder,
        "manual/basura.json",
        {"metadata": {"revisado": reviewed}, "feriados": {"hasta": "2027-03-31"}},
    )
    _write(
        folder,
        "manual/feriados.json",
        {
            "metadata": {"revisado": reviewed},
            "dias": [{"fecha": "2026-12-25"}, {"fecha": "2027-05-24"}],
        },
    )


def test_with_everything_up_to_date_it_asks_for_nothing(tmp_path):
    _data(tmp_path)
    assert _review(tmp_path, date(2026, 11, 10)) == []
    assert report([], date(2026, 11, 10)) == ""


def test_warns_about_what_expires_and_pharmacies_running_out(tmp_path):
    _data(tmp_path)
    findings = _review(tmp_path, date(2026, 11, 22))
    assert [p.topic for p in findings] == ["farmacias", "transporte"]
    assert "hasta el 2026-11-28" in findings[0].message
    assert "líneas 11, 11B vence el 2026-11-25" in findings[1].message
    text = report(findings, date(2026, 11, 22))
    assert text.startswith("Revisión automática del 2026-11-22")
    assert text.count("- [ ] ") == 2


def test_notices_for_the_same_day_go_together_and_expired_ones_do_not_count(tmp_path):
    _data(tmp_path, shifts_end="2027-04-30")
    findings = _review(tmp_path, date(2027, 3, 25))
    transport = [p for p in findings if p.topic == "transporte"]
    assert len(transport) == 1  # the one for 11 has expired; 1 and 5, together
    assert "líneas 1, 5 vence el 2027-03-31" in transport[0].message
    assert any(p.topic == "basura" for p in findings)
    assert sum(p.topic == "manual" for p in findings) == 3  # more than 90 days without a review


def test_a_failing_source_and_no_pharmacy_shifts(tmp_path):
    _data(tmp_path)
    _write(
        tmp_path,
        "estado.json",
        {
            "farmacias": {
                "ok": False,
                "actualizado": "2026-11-01T11:00:00+00:00",
                "error": "HTTPError: 404",
            }
        },
    )
    _write(tmp_path, "farmacias/turnos.json", {"turnos": []})
    findings = _review(tmp_path, date(2026, 11, 10))
    assert findings[0] == Finding(
        topic="farmacias",
        message="La fuente `farmacias` falla (su último dato bueno es del 2026-11-01): "
        "HTTPError: 404",
    )
    assert findings[1].message == "No hay turnos de farmacias publicados."


def test_warns_when_the_holiday_list_runs_out(tmp_path):
    _data(tmp_path, shifts_end="2027-06-30", reviewed="2027-04-20")
    assert not any(p.topic == "feriados" for p in _review(tmp_path, date(2027, 4, 23)))
    holidays = [p for p in _review(tmp_path, date(2027, 4, 24)) if p.topic == "feriados"]
    assert len(holidays) == 1 and "termina el 2027-05-24" in holidays[0].message
    _write(tmp_path, "manual/feriados.json", {"metadata": {"revisado": "2027-04-20"}, "dias": []})
    holidays = [p for p in _review(tmp_path, date(2027, 4, 24)) if p.topic == "feriados"]
    assert "está vacía" in holidays[0].message


def test_warns_about_unreviewed_day_off_articles(tmp_path):
    _data(tmp_path)
    _write(
        tmp_path,
        "feriados/avisos.json",
        {"avisos": [
            {"publicado": "2026-11-12", "titulo": "Noboa decreta descanso el 24 de diciembre",
             "enlace": "https://elmercurio.com.ec/decreto-24/"},
            {"publicado": "2026-11-01", "titulo": "Nota vieja", "enlace": "https://x/vieja"},
        ]},
    )  # fmt: skip
    holidays = [p for p in _review(tmp_path, date(2026, 11, 13)) if p.topic == "feriados"]
    assert len(holidays) == 1  # the old one is before the last review (2026-11-10)
    assert "«Noboa decreta descanso el 24 de diciembre»" in holidays[0].message
    assert "https://elmercurio.com.ec/decreto-24/" in holidays[0].message


def test_warns_if_the_gtfs_has_problems_or_is_missing(tmp_path):
    _data(tmp_path)
    files, _ = gtfs.build(ROUTES, LINES, STOPS)
    files["trips.txt"] = files["trips.txt"].replace("L7-ida-LV", "L7-ida-XX", 1)
    (tmp_path / "gtfs" / "cuenca-buses.zip").write_bytes(gtfs.to_zip(files))
    findings = _review(tmp_path, date(2026, 11, 10))
    assert {p.topic for p in findings} == {"gtfs"}
    assert any("L7-ida-LV" in p.message for p in findings)

    (tmp_path / "gtfs" / "cuenca-buses.zip").unlink()
    (finding,) = _review(tmp_path, date(2026, 11, 10))
    assert "No se ha publicado" in finding.message


def test_reads_the_official_validator_report_when_given(tmp_path):
    _data(tmp_path)
    validation = tmp_path / "validation"
    # On one's own computer no folder is given and it is not looked at.
    assert _review(tmp_path, date(2026, 11, 10)) == []
    # The workflow gives it: if the validator left no report, it warns.
    (finding,) = _review(tmp_path, date(2026, 11, 10), validation)
    assert "no se pudo ejecutar" in finding.message
    validation.mkdir()
    (validation / "report.json").write_text(
        json.dumps({"notices": [{"code": "x_error", "severity": "ERROR", "totalNotices": 2}]}),
        encoding="utf-8",
    )
    (finding,) = _review(tmp_path, date(2026, 11, 10), validation)
    assert finding.topic == "gtfs" and "`x_error` (2 casos)" in finding.message


def test_warns_if_a_close_holiday_does_not_say_what_changes(tmp_path):
    _data(tmp_path)

    def unlogged(today):
        return [p for p in _review(tmp_path, today) if "no está anotado qué cambia" in p.message]

    assert unlogged(date(2026, 12, 19)) == []  # six days away, not yet
    [notice] = unlogged(date(2026, 12, 20))
    assert "El 2026-12-25 es día de descanso" in notice.message
    _write(
        tmp_path,
        "manual/feriados.json",
        {
            "metadata": {"revisado": "2026-11-10"},
            "dias": [{"fecha": "2026-12-25", "servicios": {"lista": []}}],
        },
    )
    assert unlogged(date(2026, 12, 20)) == []


def test_buses_that_do_not_download_warn_only_after_three_weeks(tmp_path):
    # Cuenca en Datos changes little and at times does not answer GitHub: the last data stays.
    _data(tmp_path, shifts_end="2027-06-30", reviewed="2026-11-01")
    _write(
        tmp_path,
        "estado.json",
        {"buses": {"ok": False, "actualizado": "2026-11-19T14:46:39+00:00", "error": "URLError"}},
    )
    assert not any(p.topic == "buses" for p in _review(tmp_path, date(2026, 12, 10)))
    late = [p for p in _review(tmp_path, date(2026, 12, 11)) if p.topic == "buses"]
    assert len(late) == 1 and "último dato bueno es del 2026-11-19" in late[0].message


def test_failures_are_tolerated_only_with_tolerance_and_recent_data():
    today = date(2026, 12, 1)
    recent = {"ok": False, "actualizado": "2026-11-19T08:00:00+00:00", "error": "x"}
    old = {"ok": False, "actualizado": "2026-11-01T08:00:00+00:00", "error": "x"}
    assert is_tolerated_failure("buses", recent, today)
    assert not is_tolerated_failure("buses", old, today)
    assert not is_tolerated_failure("buses", {"ok": False, "error": "x"}, today)
    assert not is_tolerated_failure("tranvia", recent, today)
    # Movilidad lasts a week: with data from 6 days ago yes, from 12 days ago no.
    six_days_ago = {"ok": False, "actualizado": "2026-11-25T08:00:00+00:00", "error": "x"}
    assert is_tolerated_failure("movilidad", six_days_ago, today)
    assert not is_tolerated_failure("movilidad", recent, today)


def _messages(folder, today):
    return [finding.message for finding in _review(folder, today)]


def test_a_source_that_comes_incomplete_for_days_is_reported(tmp_path):
    _data(tmp_path)
    entry = {"ok": True, "actualizado": "2026-11-10T12:00:00+00:00"}
    missing = {"luz/avisos.json": {"desde": "2026-11-08", "motivo": "No se pudo buscar"}}
    missing["ide"] = {"desde": "2026-11-08", "motivo": "El mapa no responde"}
    _write(tmp_path, "estado.json", {"agua": {**entry, "incompleto": missing}})
    messages = _messages(tmp_path, date(2026, 11, 10))
    assert any("No se pudo buscar (desde el 2026-11-08)" in m for m in messages)
    assert not any("El mapa no responde" in m for m in messages)
    assert any("El mapa no responde" in m for m in _messages(tmp_path, date(2026, 11, 29)))


def test_doubtful_press_notes_are_reported_for_a_few_days(tmp_path):
    _data(tmp_path)
    note = {"publicado": "2026-11-09", "titulo": "Obra en Gapal", "enlace": "https://x/gapal"}
    _write(tmp_path, "movilidad/cierres.json", {"avisos": [], "dudosos": [note]})
    today = date(2026, 11, 10)
    assert any("Obra en Gapal" in m for m in _messages(tmp_path, today))
    assert not any("Obra en Gapal" in m for m in _messages(tmp_path, date(2026, 11, 20)))
    discarded = [{"enlace": note["enlace"]}]
    _write(tmp_path, "manual/agua.json", {"cortes": [], "descartados": discarded})
    assert not any("Obra en Gapal" in m for m in _messages(tmp_path, today))


def test_what_was_done_by_hand_once_is_remembered(tmp_path):
    _data(tmp_path)
    entry = {"que": "Horarios", "revisado": "2025-10-01", "cada_dias": 180, "como": "Compara."}
    _write(tmp_path, "manual/revisiones.json", {"revisiones": [entry]})
    expected = "Horarios: lo último es del 2025-10-01"
    assert any(m.startswith(expected) for m in _messages(tmp_path, date(2026, 11, 10)))
    assert not any(m.startswith("Horarios") for m in _messages(tmp_path, date(2026, 1, 1)))
