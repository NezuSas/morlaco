"""Where the centre of each parish of Cuenca is: an element of OpenStreetMap.

The middle of an outline is not where people live: in a large rural parish it falls on a
mountain, and that of El Batán is not even inside El Batán. The centre of a rural parish is
its main village; that of an urban one, which is a piece of the city, is a church, a square or
a public service there, preferably with the name of the parish.
"""

from __future__ import annotations

Element = tuple[str, int]

CENTERS: dict[Element, str] = {
    # Urban parishes.
    ("way", 1569310681): "Bellavista",  # Plaza Santa Cecilia
    ("way", 404994758): "Cañaribamba",  # Iglesia Cristo Salvador
    ("way", 389876513): "El Batán",  # Unidad de Policía Comunitaria El Batán
    ("way", 252683990): "El Sagrario",  # El Sagrario, Catedral Vieja
    ("way", 697642642): "El Vecino",  # Iglesia San José de El Vecino
    ("relation", 14387893): "Gil Ramírez Dávalos",  # Plaza de San Francisco
    ("node", 617155273): "Hermano Miguel",  # Iglesia Santo Hermano Miguel
    ("way", 678497795): "Huayna Cápac",  # Unidad de Policía Comunitaria Huayna Cápac
    ("node", 13265083759): "Machángara",  # Subcentro de Salud Machángara
    ("node", 617155254): "Monay",  # Iglesia Santa Teresa de Jesús - Monay
    ("way", 1081346188): "San Blas",  # Iglesia San Blas
    ("way", 389948221): "San Sebastián",  # Iglesia San Sebastián
    ("node", 2791385681): "Sucre",  # Unidad de Policía Comunitaria Sucre
    ("node", 1349270696): "Totoracocha",  # Iglesia San Pablo de Totoracocha
    ("way", 1567517346): "Yanuncay",  # Casa Comunal Yanuncay
    # Rural parishes: the village (place=village) with its name.
    ("node", 774008120): "Baños",
    ("node", 1440343114): "Chaucha",
    ("node", 774008109): "Checa",
    ("node", 10832762409): "Chiquintad",
    ("node", 874868421): "Cumbe",
    ("node", 773997400): "El Valle",
    ("node", 6981456108): "Llacao",
    ("node", 249596733): "Molleturo",
    ("node", 6088285842): "Nulti",
    ("node", 5408168089): "Octavio Cordero Palacios",
    ("node", 6088286271): "Paccha",
    ("node", 249597046): "Quingeo",
    ("node", 774008119): "Ricaurte",
    ("node", 774008079): "San Joaquín",
    ("node", 249598719): "Santa Ana",
    ("node", 774502743): "Sayausí",
    ("node", 10003466795): "Sidcay",
    ("node", 774008059): "Sinincay",
    ("node", 774008117): "Tarqui",
    ("node", 774008066): "Turi",
    ("node", 5947198437): "Victoria del Portete",
}


def query() -> str:
    """The part of an Overpass query that asks for the centres."""
    return "".join(
        f"{kind}(id:{','.join(str(id_) for other, id_ in CENTERS if other == kind)});"
        for kind in ("node", "way", "relation")
    )
