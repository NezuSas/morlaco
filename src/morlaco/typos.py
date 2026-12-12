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
    # Accents and capitals of the neighbourhoods and the health centres.
    "Altos de Machangara": "Altos de Machángara",
    "Ascención": "Ascensión",
    "Barabon": "Barabón",
    "Barrio la Alborada": "Barrio La Alborada",
    "Bellavista El valle": "Bellavista El Valle",
    "CONDOMINIO BALCONES DEL VALLE - ETAPA II": "Condominio Balcones del Valle - Etapa 2",
    "Chicta rrumi": "Chicta Rrumi",
    "Clinica": "Clínica",
    "Condominio Paris": "Condominio París",
    "Corazon de Jesus": "Corazón de Jesús",
    "Corazón de Jesus": "Corazón de Jesús",
    "El Balcon": "El Balcón",
    "El Jardin": "El Jardín",
    "El Porton": "El Portón",
    "El Tablon": "El Tablón",
    "Hospital del Rio": "Hospital del Río",
    "Jesus del Gran Poder": "Jesús del Gran Poder",
    "Laguna del sol": "Laguna del Sol",
    "Las Orquideas": "Las Orquídeas",
    "Los Angeles": "Los Ángeles",
    "Marical Lamar": "Mariscal Lamar",
    "Ochoa Leon": "Ochoa León",
    "Orillas Del Rio": "Orillas del Río",
    "PLAZA DEL OTORONGO": "Plaza del Otorongo",
    "Poligono de Tiro": "Polígono de Tiro",
    "Retencion": "Retención",
    "Rio Amarillo": "Río Amarillo",
    "Rio Machangara": "Río Machángara",
    "Salud El Paraiso": "Salud El Paraíso",
    "Salud Machangara": "Salud Machángara",
    "San Andres Alto": "San Andrés Alto",
    "San Martin": "San Martín",
    "Santa Maria": "Santa María",
    "Santa Sofia": "Santa Sofía",
    "Sayausi": "Sayausí",
    "Union y Progreso": "Unión y Progreso",
    "del Machangara": "del Machángara",
    "las Orquideas": "las Orquídeas",
    "los Medicos": "los Médicos",
    "materno infantil del iess": "materno infantil del IESS",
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
    # The avenue is Ordóñez Lasso, as the Municipio and the press write it.
    "Ordóñez Laso": "Ordóñez Lasso",
    "Ordóñez Lazo": "Ordóñez Lasso",
    "Ordoñez Lazo": "Ordoñez Lasso",
    "Ordóñez Yvirgen": "Ordóñez y Virgen",
    "Panamamericana": "Panamericana",
    "Parroquia Chuquintad": "Parroquia Chiquintad",
    "Pataforma": "Plataforma",
    "Pio Braco": "Pío Bravo",
    "Pío Braco": "Pío Bravo",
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
