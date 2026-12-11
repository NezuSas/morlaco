"""Names that the sources publish with a mistake, and how they are really written.

A short list kept by hand, only with evident mistakes: a name that might be right, or whose
correction is doubtful, stays as it came. Whole words are replaced, never part of one.
"""

from __future__ import annotations

import re

CORRECTIONS = {
    # OpenStreetMap: hospitals, pharmacies, neighbourhoods and housing developments.
    "Hospital Munipal": "Hospital Municipal",
    "Famacia": "Farmacia",
    "Farmaci VIDA": "Farmacia Vida",
    "Farmacía": "Farmacia",
    "farmacia po´pular": "Farmacia Popular",
    "Panalera": "Pañalera",
    "Phamarcy's": "Pharmacy's",
    "San Martin de Ricaute": "San Martín de Ricaurte",
    "Condominio Ricuarte": "Condominio Ricaurte",
    "CondominioTurin": "Condominio Turín",
    "Condominnio": "Condominio",
    "Cuidadela Jardin de laSierra": "Ciudadela Jardín de la Sierra",
    "Noviemrbre": "Noviembre",
    "SantaTeresita": "Santa Teresita",
    "URBANIZACIÓN LOS CAPULIES": "Urbanización Los Capulíes",
    # The city's bus stops.
    "12 de Abirl": "12 de Abril",
    "Aberaldo J. Andrade": "Abelardo J. Andrade",
    "Abelardo J.. Andrade": "Abelardo J. Andrade",
    "Ansterdam": "Amsterdam",
    "Av. España y Avla": "Av. España y Ávila",
    "Av. Mirafloresy Calle": "Av. Miraflores y Calle",
    "Calle Se las Laderas": "Calle de las Laderas",
    "Cale Huila": "Calle Huila",
    "Cija de León": "Cieza de León",
    "Gonzales Suárez": "González Suárez",
    "León Xlll": "León XIII",
    "los Cañarís": "los Cañaris",
    "los Ceresos": "los Cerezos",
    "Lupe de Vega": "Lope de Vega",
    "Mareano Cueva": "Mariano Cueva",
    "Ordóñez Laso": "Ordóñez Lazo",
    "Ordóñez Yvirgen": "Ordóñez y Virgen",
    "Panamamericana": "Panamericana",
    "Parroquia Chuquintad": "Parroquia Chiquintad",
    "Pataforma": "Plataforma",
    "Pio Braco": "Pío Bravo",
    "Quiteno Libre": "Quiteño Libre",
    "Sector los Ranoles": "Sector los Ramales",
    # The city's nearby services and the bus card shops.
    "Antonio Bprrero": "Antonio Borrero",
    "Cyber Intenet": "Cyber Internet",
    "Mariscal la Lamar": "Mariscal Lamar",
    "Multipanales Ecomicos": "Multipañales Económicos",
}
_TYPO = re.compile(
    r"(?<!\w)(?:"
    + "|".join(re.escape(wrong) for wrong in sorted(CORRECTIONS, key=len, reverse=True))
    + r")(?!\w)"
)


def fix_typos(name: str) -> str:
    """The name with its known mistakes corrected."""
    return _TYPO.sub(lambda match: CORRECTIONS[match.group()], name)
