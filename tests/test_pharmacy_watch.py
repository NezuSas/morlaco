import json
from datetime import date

from morlaco import pharmacy_watch as watch
from morlaco.output import DataReader
from morlaco.review_report import DataReviewer

MONDAY = date(2026, 11, 23)
NEXT_MONDAY = date(2026, 11, 30)


def pharmacy(i, name=None, **extra):
    return {
        "osm": f"node/{i}",
        "nombre": name or f"Farmacia {i}",
        "lat": -2.9 + i / 10000,
        "lon": -79.0,
        "direccion": None,
        "telefono": None,
        "horario": None,
        **extra,
    }


def pharmacy_list(pharmacies):
    return {"metadata": {"titulo": "Farmacias de Cuenca"}, "farmacias": pharmacies}


def test_the_first_time_it_is_published_as_is():
    new_list = pharmacy_list([pharmacy(1)])
    assert watch.combine(new_list, None, None, MONDAY) == new_list


def test_notes_what_was_added_removed_and_changed():
    previous = pharmacy_list([pharmacy(1), pharmacy(2), pharmacy(3)])
    new_list = pharmacy_list([pharmacy(1), pharmacy(3, horario="Mo-Su 08:00-20:00"), pharmacy(4)])
    data = watch.combine(new_list, previous, None, MONDAY)
    assert [f["osm"] for f in data["farmacias"]] == ["node/1", "node/3", "node/4"]
    assert data["metadata"]["cambios"] == [
        {
            "fecha": "2026-11-23",
            "nuevas": [{"osm": "node/4", "nombre": "Farmacia 4"}],
            "quitadas": [{"osm": "node/2", "nombre": "Farmacia 2"}],
            "cambiadas": [{"osm": "node/3", "nombre": "Farmacia 3", "campos": ["horario"]}],
        }
    ]
    assert "detenidas" not in data["metadata"]
    # Unreviewed, the next week adds to the previous one; reviewed, it is forgotten.
    other = pharmacy_list([*new_list["farmacias"], pharmacy(5)])
    not_reviewed = watch.combine(other, data, None, NEXT_MONDAY)["metadata"]["cambios"]
    assert [c["fecha"] for c in not_reviewed] == ["2026-11-23", "2026-11-30"]
    reviewed = watch.combine(other, data, MONDAY, NEXT_MONDAY)["metadata"]["cambios"]
    assert [c["fecha"] for c in reviewed] == ["2026-11-30"]


def test_the_limit_holds_what_comes_all_at_once_until_reviewed():
    previous = pharmacy_list([pharmacy(i) for i in range(30)])
    # 25 new ones: they are not published; the others stay.
    new_list = pharmacy_list([pharmacy(i) for i in range(55)])
    data = watch.combine(new_list, previous, None, MONDAY)
    assert len(data["farmacias"]) == 30
    assert data["metadata"]["detenidas"] == {"desde": "2026-11-23", "nuevas": 25, "quitadas": 0}
    assert data["metadata"]["cambios"] == []
    # The next week they are still held, since the same date.
    other = watch.combine(new_list, data, None, NEXT_MONDAY)
    assert len(other["farmacias"]) == 30
    assert other["metadata"]["detenidas"]["desde"] == "2026-11-23"
    # Once reviewed, they are published without being reported again.
    accepted = watch.combine(new_list, other, date(2026, 11, 24), NEXT_MONDAY)
    assert len(accepted["farmacias"]) == 55
    assert "detenidas" not in accepted["metadata"] and accepted["metadata"]["cambios"] == []


def test_a_mass_removal_is_held_too():
    previous = pharmacy_list([pharmacy(i) for i in range(40)])
    new_list = pharmacy_list([pharmacy(i) for i in range(10)])
    data = watch.combine(new_list, previous, None, MONDAY)
    assert len(data["farmacias"]) == 40
    assert data["metadata"]["detenidas"]["quitadas"] == 30


def test_the_points_of_the_review():
    previous = pharmacy_list([pharmacy(1), pharmacy(2)])
    new_list = pharmacy_list([pharmacy(1, name="Farmacia Nueva Era"), pharmacy(3)])
    data = watch.combine(new_list, previous, None, MONDAY)
    [point] = watch.pending(data, None)
    assert "desde el 2026-11-23" in point
    assert "1 nueva: [Farmacia 3](https://www.openstreetmap.org/node/3/history)" in point
    assert "1 quitada: [Farmacia 2]" in point and "1 con cambios: [Farmacia Nueva Era]" in point
    assert "`datos/manual/farmacias.json`" in point
    # With the review date set, it is no longer reported (even before Monday's download).
    assert watch.pending(data, MONDAY) == []

    held = watch.combine(
        pharmacy_list([pharmacy(i) for i in range(30)]), pharmacy_list([pharmacy(1)]), None, MONDAY
    )
    [point] = watch.pending(held, None)
    assert "29 farmacias nuevas" in point and "no se publican desde el 2026-11-23" in point
    assert watch.pending(held, MONDAY) == []


def test_the_daily_review_and_the_update_use_the_watch(tmp_path):
    (tmp_path / "ciudad").mkdir()
    (tmp_path / "manual").mkdir()
    previous = pharmacy_list([pharmacy(i) for i in range(30)])
    (tmp_path / "ciudad" / "farmacias.json").write_text(json.dumps(previous), encoding="utf-8")
    (tmp_path / "manual" / "farmacias.json").write_text('{"revisado": null}', encoding="utf-8")
    reader = DataReader(tmp_path)
    new_list = pharmacy_list([pharmacy(i) for i in range(60)])
    published = watch.PharmacyWatch(reader, MONDAY).guard(new_list)
    assert len(published["farmacias"]) == 30
    (tmp_path / "ciudad" / "farmacias.json").write_text(json.dumps(published), encoding="utf-8")
    messages = [finding.message for finding in DataReviewer(reader, MONDAY).review()]
    assert any("30 farmacias nuevas" in m for m in messages)
