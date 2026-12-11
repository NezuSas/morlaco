import hashlib

from morlaco import cli
from morlaco.output import DataStore


def test_every_data_file_has_its_fingerprint(tmp_path):
    store = DataStore(tmp_path)
    store.write("agua/avisos.json", {"avisos": []})
    store.write("estado.json", {"agua": {}})
    store.write("agua/cortes.ics", "BEGIN:VCALENDAR")
    assert cli.main(["fingerprints", "--data", str(tmp_path)]) == 0
    cli.main(["fingerprints", "--data", str(tmp_path)])  # nor its own, the second time
    content = (tmp_path / "agua" / "avisos.json").read_bytes()
    assert store.read_json("huellas.json") == {
        "agua/avisos.json": hashlib.sha256(content).hexdigest()
    }
