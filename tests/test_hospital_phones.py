from morlaco.hospital_phones import HospitalPhones
from morlaco.output import DataStore


def test_the_phone_kept_by_hand_wins(tmp_path):
    store = DataStore(tmp_path)
    store.write("manual/hospitales.json", {"hospitales": [{"nombre": "A", "telefono": "1"}]})
    places = [{"nombre": "A", "telefono": "9"}, {"nombre": "B", "telefono": "2"}]
    result = HospitalPhones(store).guard({"lugares": places})
    assert [p["telefono"] for p in result["lugares"]] == ["1", "2"]
