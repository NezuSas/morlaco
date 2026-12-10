import json

from morlaco.output import DataReader, DataStore, to_text


def test_a_featurecollection_has_one_feature_per_line_and_is_valid_json():
    collection = {
        "type": "FeatureCollection",
        "metadata": {"fuente": "EMAC EP"},
        "features": [
            {"type": "Feature", "properties": {"zona": n}, "geometry": None} for n in (1, 2)
        ],
    }
    text = to_text(collection)
    assert json.loads(text) == collection
    lines = text.splitlines()
    assert sum('"type":"Feature"' in line for line in lines) == 2
    assert "EMAC EP" in text  # characters are not escaped


def test_a_missing_or_broken_file_is_found_as_empty(tmp_path):
    (tmp_path / "rota.json").write_text("{", encoding="utf-8")
    reader = DataReader(tmp_path)
    assert reader.find_json("no-existe.json") == {} and reader.find_json("rota.json") == {}
    assert reader.find_bytes("no-existe.zip") is None


def test_bytes_are_written_as_binary(tmp_path):
    store = DataStore(tmp_path)
    store.write("gtfs/feed.zip", b"PK\r\n")
    assert store.find_bytes("gtfs/feed.zip") == b"PK\r\n"
