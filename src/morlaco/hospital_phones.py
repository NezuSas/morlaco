"""The phones of the hospitals, kept by hand.

OpenStreetMap has almost none and anyone can change them there, so those of the main hospitals
come from an official page (datos/manual/hospitales.json) and win over OpenStreetMap's.
"""

from __future__ import annotations

from typing import Any

from morlaco.output import DataReader


class HospitalPhones:
    FILE = "ciudad/salud.json"
    MANUAL_FILE = "manual/hospitales.json"

    def __init__(self, reader: DataReader) -> None:
        self._reader = reader

    def guard(self, health: dict[str, Any]) -> dict[str, Any]:
        reviewed = self._reader.find_json(self.MANUAL_FILE).get("hospitales", [])
        phones = {hospital["nombre"]: hospital["telefono"] for hospital in reviewed}
        return {
            **health,
            "lugares": [
                {**place, "telefono": phones.get(place["nombre"], place["telefono"])}
                for place in health["lugares"]
            ],
        }
