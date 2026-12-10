import json
from datetime import date

from test_gtfs import LINES, ROUTES, STOPS

from morlaco import gtfs, review_gtfs

TODAY = date(2026, 11, 19)


def _feed(**changes):
    files, _ = gtfs.build(ROUTES, LINES, STOPS)
    for name, (old, new) in changes.items():
        assert old in files[name]
        files[name] = files[name].replace(old, new, 1)
    return files


def _problems(files, today=TODAY):
    return review_gtfs.problems(gtfs.to_zip(files), today)


def test_the_feed_morlaco_builds_has_no_problems():
    assert _problems(_feed()) == []


def test_unreadable_or_incomplete_zip():
    assert "no se puede leer" in review_gtfs.problems(b"no es un zip", TODAY)[0]
    files = _feed()
    del files["shapes.txt"]
    assert _problems(files) == ["Faltan archivos en el feed: shapes.txt."]


def test_broken_references():
    problems = _problems(_feed(**{"trips.txt": ("L7-ida-LV", "L7-ida-XX")}))
    # The trip left without stops, and the stops that point to a trip that does not exist.
    assert "stop_times.txt usa un `trip_id` que no existe: L7-ida-LV." in problems
    assert "Viajes con menos de dos paradas: L7-ida-XX." in problems


def test_stop_outside_cuenca_and_impossible_frequency():
    files = _feed(
        **{
            "stops.txt": ("-2.9", "-0.2"),
            "frequencies.txt": ("540", "0"),
        }
    )
    problems = _problems(files)
    assert any(p.startswith("Paradas fuera de Cuenca") for p in problems)
    assert "Frecuencias con horas o intervalo imposibles: L7-ida-LV." in problems


def test_times_that_go_back():
    files = _feed()
    lines = files["stop_times.txt"].splitlines()
    i = next(n for n, row in enumerate(lines) if row.startswith("L7-ida-LV,") and ",2," in row)
    fields = lines[i].split(",")
    fields[1] = fields[2] = "05:00:00"
    lines[i] = ",".join(fields)
    files["stop_times.txt"] = "\n".join(lines) + "\n"
    assert _problems(files) == ["Viajes cuya hora o distancia retrocede entre paradas: L7-ida-LV."]


def test_warns_before_the_calendar_expires():
    assert _problems(_feed(), date(2027, 11, 15)) == [
        "El calendario del feed vence el 2027-12-31: alarga `END` en `src/morlaco/gtfs.py`."
    ]
    assert "venció" in _problems(_feed(), date(2028, 1, 2))[0]


REPORT = {
    "summary": {"validatorVersion": "8.0.1"},
    "notices": [
        {
            "code": "stop_too_far_from_shape",
            "severity": "WARNING",
            "totalNotices": 18,
            "sampleNotices": [{"tripId": "L13-retorno-LV", "stopId": "P1", "match": [0, 0]}],
        },
        {
            "code": "foreign_key_violation",
            "severity": "ERROR",
            "totalNotices": 1,
            "sampleNotices": [
                {"childFilename": "trips.txt", "childFieldName": "route_id", "fieldValue": "LX"}
            ],
        },
        {"code": "unknown_column", "severity": "INFO", "totalNotices": 3, "sampleNotices": []},
    ],
}


def test_validator_without_notices_asks_for_nothing():
    report = json.dumps({"summary": {}, "notices": []}).encode()
    assert review_gtfs.validator_notices(report, b'{"notices": []}') == []


def test_validator_lists_errors_first_and_skips_informative_notices():
    errors, notices = review_gtfs.validator_notices(json.dumps(REPORT).encode())
    assert errors.startswith("El validador oficial da un error `foreign_key_violation` (1 caso;")
    assert "fieldValue=LX" in errors
    assert errors.endswith("rules.html#foreign_key_violation-rule")
    assert "un aviso `stop_too_far_from_shape` (18 casos;" in notices


def test_validator_that_did_not_run_or_failed_internally():
    assert "no se pudo ejecutar" in review_gtfs.validator_notices(None)[0]
    assert "no se puede leer" in review_gtfs.validator_notices(b"{")[0]
    empty = json.dumps({"notices": []}).encode()
    failure = json.dumps({"notices": [{"code": "runtime_exception_in_validator_error"}]}).encode()
    assert review_gtfs.validator_notices(empty, failure) == [
        "El validador oficial tuvo errores internos: runtime_exception_in_validator_error."
    ]
