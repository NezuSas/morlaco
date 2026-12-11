"""Is what a source brought complete? What comes half done is not published.

A source may answer with only a part of its data: three garbage zones instead of eight, half of
the streets. Publishing that would erase the rest of Cuenca from people's phones, so the source
counts as failed and its last good files stay.
"""

from __future__ import annotations

from collections.abc import Collection, Iterator, Mapping
from typing import Any

from morlaco.output import DataReader

#: The list to count in each file. Those that shrink by themselves (notices, weekly shifts) are
#: not here, nor the list of pharmacies, which has its own watch (pharmacy_watch.py).
COUNTED = {
    "recoleccion/zonas.geojson": "features",
    "buses/lineas.geojson": "features",
    "buses/paradas.geojson": "features",
    "buses/parroquiales.json": "lineas",
    "buses/recorridos.json": "recorridos",
    "buses/rutas.json": "rutas",
    "buses/tranvia.geojson": "features",
    "buses/turnos.json": "lineas",
    "calles/calles.geojson": "features",
    "ciudad/barrios.json": "barrios",
    "ciudad/cerca.geojson": "features",
    "ciudad/parroquias.geojson": "features",
    "ciudad/salud.json": "lugares",
    "movilidad/bicicletas.geojson": "features",
    "movilidad/carga.geojson": "features",
    "movilidad/ciclovias.geojson": "features",
}
#: Those that always have the same number.
EXACT = {"recoleccion/zonas.geojson": 8}
#: What is drawn on the map of the city: south, west, north and east (with its parishes).
IN_CUENCA = (
    "recoleccion/zonas.geojson",
    "buses/paradas.geojson",
    "buses/lineas.geojson",
    "buses/tranvia.geojson",
    "ciudad/cerca.geojson",
    "movilidad/bicicletas.geojson",
    "movilidad/ciclovias.geojson",
    "movilidad/carga.geojson",
)
SOUTH, WEST, NORTH, EAST = -3.14, -79.22, -2.72, -78.8
MAX_LOSS = 0.2


class IncompleteData(ValueError):
    """A source brought less than it should, or something out of place."""


class QualityGate:
    """Compares what a source brought with what is published."""

    def __init__(self, reader: DataReader, accept_fewer: Collection[str] = ()) -> None:
        self._reader = reader
        #: Sources whose reduction a person has checked: they may shrink this time.
        self._accept_fewer = accept_fewer

    def check(self, source: str, files: Mapping[str, Any]) -> None:
        """Raises IncompleteData if any of the files must not be published."""
        for path, content in files.items():
            if path in COUNTED:
                self._check_size(source, path, content)
            if path in IN_CUENCA:
                self._check_place(path, content)

    def _check_size(self, source: str, path: str, content: Any) -> None:
        size = _size(path, content)
        expected = EXACT.get(path)
        before = _size(path, self._reader.find_json(path))
        too_few = size < expected if expected else size < before * (1 - MAX_LOSS)
        if size == 0 or (too_few and source not in self._accept_fewer):
            raise IncompleteData(
                f"datos/{path} llegó con {size} elementos y había {expected or before}: "
                "se conserva lo anterior. Si el cambio es de verdad, se acepta con "
                f"`morlaco update {source} --accept-fewer`"
            )

    @staticmethod
    def _check_place(path: str, content: Any) -> None:
        for feature in content["features"]:
            for lon, lat in _points((feature.get("geometry") or {}).get("coordinates") or []):
                if not (WEST < lon < EAST and SOUTH < lat < NORTH):
                    raise IncompleteData(f"datos/{path} trae un punto fuera de Cuenca: {lon},{lat}")


def _size(path: str, content: Any) -> int:
    items = content.get(COUNTED[path]) if isinstance(content, dict) else None
    return len(items or ())


def _points(coordinates: Any) -> Iterator[tuple[float, float]]:
    if not coordinates:
        return
    if isinstance(coordinates[0], (int, float)):
        yield coordinates[0], coordinates[1]
    else:
        for part in coordinates:
            yield from _points(part)
