import json
from datetime import date

import pytest
from test_press import article

from morlaco.sources import roads

REPORT = (
    "Este es el estado de las vías, según el ECU 911. Cuenca – Molleturo – Naranjal: el paso es "
    "parcial en los kilómetros 71 y 80. Cumbe – La Jarata – Oña: habilitada. "
    "Zhud – Cochancay – El Triunfo: cerrada en el sector Javín."
)


def _states(body, title=""):
    return {r.road: r.state for r in roads.read_states(body, title)}


def test_the_state_of_each_highway_is_read():
    states = _states(REPORT)
    assert states["Cuenca – Molleturo – Naranjal"] == "parcial"
    assert states["Zhud – Cochancay – El Triunfo"] == "cerrada"


def test_the_way_around_is_not_taken_for_the_closed_one():
    states = _states(
        "El MIT decidió cerrar la vía por seguridad. Mientras dure el cierre, las personas "
        "tienen que tomar la vía Zhud–Cochancay–El Triunfo.",
        "Cerrada la vía Cuenca-Molleturo-El Empalme por deslizamiento",
    )
    assert states == {"Cuenca – Molleturo – Naranjal": "cerrada"}


def test_only_the_highways_that_are_not_open_are_published():
    articles = [article("Así están las vías de Azuay", REPORT, "2026-12-09T07:00:00")]
    content = json.dumps(articles).encode()
    reader = roads.RoadReportReader(lambda _: content, lambda: date(2026, 12, 10))
    published = reader.read()["vias"]
    assert [r["estado"] for r in published] == ["cerrada", "parcial"]
    assert all(r["fecha"] == "2026-12-09" and r["fuente"]["url"] for r in published)


@pytest.mark.parametrize("title", ["Así están las vías de Azuay y Cañar este 6 de diciembre"])
def test_a_road_report_is_known_by_its_headline(title):
    assert roads.is_road_report(title)
    assert not roads.is_road_report("El Deportivo Cuenca ganó en casa")
