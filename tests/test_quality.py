import pytest

from morlaco.output import DataStore
from morlaco.quality import IncompleteData, QualityGate


def _stops(count, lon=-79.0):
    point = {"type": "Point", "coordinates": [lon, -2.9]}
    return {"features": [{"geometry": point}] * count}


@pytest.fixture
def store(tmp_path):
    store = DataStore(tmp_path)
    store.write("buses/paradas.geojson", _stops(100))
    return store


def test_a_list_that_loses_more_than_a_fifth_is_not_published(store):
    gate = QualityGate(store)
    gate.check("buses", {"buses/paradas.geojson": _stops(80)})
    with pytest.raises(IncompleteData, match="79 elementos y había 100"):
        gate.check("buses", {"buses/paradas.geojson": _stops(79)})


def test_a_person_may_accept_the_loss_but_never_an_empty_list(store):
    gate = QualityGate(store, accept_fewer=["buses"])
    gate.check("buses", {"buses/paradas.geojson": _stops(10)})
    with pytest.raises(IncompleteData):
        gate.check("buses", {"buses/paradas.geojson": _stops(0)})


def test_there_are_always_eight_garbage_zones(store):
    with pytest.raises(IncompleteData):
        QualityGate(store).check("recoleccion", {"recoleccion/zonas.geojson": _stops(7)})
    QualityGate(store).check("recoleccion", {"recoleccion/zonas.geojson": _stops(8)})


def test_a_point_outside_cuenca_is_not_published(store):
    with pytest.raises(IncompleteData, match="fuera de Cuenca"):
        QualityGate(store).check("buses", {"buses/paradas.geojson": _stops(100, lon=-80.5)})
