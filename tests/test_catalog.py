"""The catalogue (datos/indice.json) has to describe exactly what is published."""

import json
from pathlib import Path

import pytest

from morlaco import catalog
from morlaco.sources import registry

DATA = Path(__file__).parent.parent / "datos"


def _files(dataset):
    """The paths of a dataset: several, separated by commas, share a folder."""
    parts = [p.strip() for p in dataset["archivo"].split(",")]
    folder = parts[0].rsplit("/", 1)[0] + "/" if "/" in parts[0] else ""
    return [p if "/" in p else folder + p for p in parts]


def test_every_dataset_is_complete():
    ids = [c["id"] for c in catalog.DATASET_CATALOG]
    assert len(ids) == len(set(ids))
    for c in catalog.DATASET_CATALOG:
        for key in ("titulo", "descripcion", "formato", "frecuencia", "fuente", "licencia"):
            assert c[key].strip(), (c["id"], key)
        assert c["fuente_morlaco"] is None or c["fuente_morlaco"] in registry.SOURCE_KEYS, c["id"]


def test_every_dataset_has_its_english_version():
    assert set(catalog.EN) == {c["id"] for c in catalog.DATASET_CATALOG}
    for c in catalog.DATASET_CATALOG:
        en = catalog.EN[c["id"]]
        for key in ("titulo", "descripcion", "frecuencia"):
            assert en[key].strip(), (c["id"], key)
        assert set(en["campos"]) == set(c["campos"]), c["id"]
        assert c["licencia"] in catalog.LICENSES_EN
    # In English no format or source keeps words in Spanish.
    for dataset in catalog.index()["conjuntos"]:
        for key in ("formato", "fuente"):
            text = dataset["en"][key]
            assert not any(
                p in text for p in ("polígonos", "líneas", "puntos", " y ", "portal Cuenca")
            ), text


@pytest.mark.data
def test_the_files_of_the_catalogue_exist():
    for c in catalog.DATASET_CATALOG:
        for file in _files(c):
            if "zona-N" in file:
                assert (DATA / "recoleccion" / "calendarios" / "zona-1.ics").exists()
                continue
            assert (DATA / file).exists(), file


@pytest.mark.data
def test_everything_the_cli_writes_is_in_the_catalogue():
    state = json.loads((DATA / "estado.json").read_text(encoding="utf-8"))
    described = {a for c in catalog.DATASET_CATALOG for a in _files(c)}
    for name, e in state.items():
        for file in e.get("archivos", []):
            if file.startswith("recoleccion/calendarios/"):
                continue  # described together as zona-N.ics
            assert file in described, f"{name}: {file} is not in the catalogue"


@pytest.mark.data
def test_the_published_index_is_up_to_date():
    published = json.loads((DATA / "indice.json").read_text(encoding="utf-8"))
    assert published == json.loads(json.dumps(catalog.index())), (
        "datos/indice.json does not match catalog.py: run `morlaco update agua`"
    )
    assert published["version"] == 1
    assert all(c["url"].startswith(catalog.BASE) for c in published["conjuntos"])
