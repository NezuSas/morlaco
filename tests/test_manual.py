"""Checks the hand-kept data (datos/manual/), so that no mistake is published."""

import json
import re
from datetime import date
from pathlib import Path

import pytest

MANUAL = Path(__file__).parent.parent / "datos" / "manual"
pytestmark = pytest.mark.data


@pytest.fixture(scope="module")
def transport():
    return json.loads((MANUAL / "transporte.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def garbage():
    return json.loads((MANUAL / "basura.json").read_text(encoding="utf-8"))


def _date(text):
    return date.fromisoformat(text)


def test_water_cuts_are_complete_and_have_a_source():
    data = json.loads((MANUAL / "agua.json").read_text(encoding="utf-8"))
    assert isinstance(data["cortes"], list) and isinstance(data["descartados"], list)
    for outage in data["cortes"]:
        _date(outage["fecha"])
        assert outage["desde"] < outage["hasta"] or outage["hasta"] in ("24:00", "00:00")
        for language in ("es", "en"):
            assert outage[language]["sectores"].strip()
        assert outage["fuente"]["nombre"] and outage["fuente"]["url"].startswith("https://")
    for discarded in data["descartados"]:
        assert discarded["enlace"].startswith("https://") and discarded["motivo"].strip()


def test_garbage_holidays_have_a_source_and_an_expiry_date(garbage):
    holidays = garbage["feriados"]
    assert holidays["es"].strip() and holidays["en"].strip()
    assert (
        _date(holidays["desde"])
        <= _date(garbage["metadata"]["revisado"])
        <= _date(holidays["hasta"])
    )
    assert holidays["fuente"]["url"].startswith("https://")


def test_garbage_drop_off_places_are_complete_in_both_languages(garbage):
    ids = [d["id"] for d in garbage["donde_llevar"]]
    assert ids and len(ids) == len(set(ids))
    for destination in garbage["donde_llevar"]:
        for language in ("es", "en"):
            assert destination[language]["que"].strip() and destination[language]["donde"].strip()
        assert destination["fuente"]["nombre"] and destination["fuente"]["url"].startswith(
            "https://"
        )
    assert garbage["funda_celeste"]["materiales"]
    assert garbage["contacto"]["linea"] == "139"


def test_holidays_are_complete_sorted_and_have_a_source():
    data = json.loads((MANUAL / "feriados.json").read_text(encoding="utf-8"))
    dates = [day["fecha"] for day in data["dias"]]
    assert dates and dates == sorted(set(dates)), "dates in order and not repeated"
    for day in data["dias"]:
        _date(day["fecha"])
        assert day["tipo"] in ("nacional", "local", "suspension")
        assert day["es"].strip() and day["en"].strip()
        assert day["fuente"]["nombre"] and day["fuente"]["url"].startswith("https://")
        # What the institutions announced for that day, if noted: in both languages and with
        # its source (an empty list says that someone looked and there was nothing).
        if "servicios" in day:
            services = day["servicios"]
            for announcement in services["lista"]:
                assert announcement["es"].strip() and announcement["en"].strip()
            if services["lista"]:
                assert services["fuente"]["nombre"]
                assert services["fuente"]["url"].startswith("https://")
    _date(data["metadata"]["revisado"])
    for note in data.get("descartados", []):
        assert note["enlace"].startswith("https://")


def test_fares_have_a_source_and_sensible_values(transport):
    bus, tram = transport["tarifas"]["bus"], transport["tarifas"]["tranvia"]
    assert 0 < bus["personalizada_preferencial"] < bus["personalizada"] < bus["sin_subsidio"] < 1
    assert 0 < tram["normal"] < 1 and 0 < tram["descuento_preferencial"] < 1
    for fare in (bus, tram):
        assert fare["fuente"].startswith("https://")


def test_line_notices_are_complete_in_both_languages(transport):
    assert transport["avisos"]
    for notice in transport["avisos"]:
        assert notice["lineas"] and all(isinstance(line, str) for line in notice["lineas"])
        assert _date(notice["desde"]) <= _date(notice["hasta"])
        assert notice["es"].strip() and notice["en"].strip()
        assert notice["fuente"].startswith("https://")


def test_line_notices_name_existing_lines():
    routes = Path(__file__).parent.parent / "datos" / "buses" / "rutas.json"
    if not routes.exists():
        pytest.skip("datos/buses/rutas.json is missing (morlaco update buses)")
    lines = {r["linea"] for r in json.loads(routes.read_text(encoding="utf-8"))["rutas"]}
    transport = json.loads((MANUAL / "transporte.json").read_text(encoding="utf-8"))
    for notice in transport["avisos"]:
        assert set(notice["lineas"]) <= lines, notice["lineas"]


def test_tram_frequency(transport):
    frequency = transport["tranvia"]["frecuencia_min"]
    assert 0 < frequency["lunes_viernes"] <= frequency["fin_de_semana"] <= 60
    assert transport["tranvia"]["fuente"].startswith("https://")


def test_garbage_rural_rule_in_both_languages_with_a_source(garbage):
    rural = garbage["rural"]
    assert "08:00" in rural["es"] and "8:00 am" in rural["en"]
    assert rural["fuente"]["url"].startswith("https://emac.gob.ec/")


def test_known_places_are_in_cuenca_and_have_their_osm_element():
    data = json.loads((MANUAL / "lugares.json").read_text(encoding="utf-8"))
    assert data["metadata"]["fuente"] and data["metadata"]["licencia"]
    places = data["lugares"]
    assert len(places) >= 10
    names = [place["nombre"] for place in places]
    assert len(names) == len(set(names)), "there are repeated names"
    for place in places:
        assert -3.0 < place["lat"] < -2.8 and -79.1 < place["lon"] < -78.9, place["nombre"]
        assert place["osm"].split("/")[0] in {"node", "way", "relation"}, place["nombre"]


def _english(value, inside=False):
    """The texts under an "en" key, at any depth."""
    if isinstance(value, str):
        return [value] if inside else []
    if isinstance(value, dict):
        return [t for key, v in value.items() for t in _english(v, inside or key == "en")]
    if isinstance(value, list):
        return [t for v in value for t in _english(v, inside)]
    return []


def test_the_english_is_american():
    months = "January|February|March|April|May|June|July|August|September|October|November|December"
    british = re.compile(
        r"(?i:labour|\b(centi|kilo)?met(re)s?\b|neighbour|rubbish|licences?\b|timetable|colour|"
        rf"centre\b)|\b\d{{1,2}} (?:{months})\b|\b\d{{1,2}}:\d{{2}}(?! [ap]m)"
    )
    texts = [
        text
        for file in sorted(MANUAL.glob("*.json"))
        for text in _english(json.loads(file.read_text(encoding="utf-8")))
    ]
    assert texts
    for text in texts:
        # "Av. 24 de Mayo" is a street, not a date.
        assert not british.search(text), text


def test_city_notices_are_complete_and_have_a_source():
    notices = json.loads((MANUAL / "avisos.json").read_text(encoding="utf-8"))["avisos"]
    for notice in notices:
        assert _date(notice["fecha"]) <= _date(notice["hasta"])
        assert notice["tipo"] in {"luz", "agua", "via", "lluvia", "evento", "otro"}
        for language in ("es", "en"):
            assert notice[language]["titulo"].strip() and len(notice[language]["titulo"]) <= 60
            assert notice[language]["texto"].strip()
        assert notice["fuente"]["nombre"] and notice["fuente"]["url"].startswith("https://")


def test_hospital_phones_have_a_source_and_their_hospital():
    hospitals = json.loads((MANUAL / "hospitales.json").read_text(encoding="utf-8"))["hospitales"]
    health = MANUAL.parent / "ciudad" / "salud.json"
    known = {p["nombre"] for p in json.loads(health.read_text(encoding="utf-8"))["lugares"]}
    for hospital in hospitals:
        assert hospital["nombre"] in known
        assert re.fullmatch(r"\+593 7 \d{3} \d{4}", hospital["telefono"])
        assert hospital["fuente"]["url"].startswith("https://")


def test_reminders_have_a_date():
    reminders = json.loads((MANUAL / "revisiones.json").read_text(encoding="utf-8"))["revisiones"]
    for reminder in reminders:
        assert reminder["que"] and reminder["como"] and reminder["cada_dias"] > 0
        _date(reminder["revisado"])
