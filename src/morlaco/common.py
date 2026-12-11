"""Helpers shared by the sources: text, times, dates and results."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any

from morlaco.typos import fix_typos

# Cuenca is at UTC-5 all year round (Ecuador does not change its clocks).
CUENCA_TZ = timezone(timedelta(hours=-5))

WEEKDAYS: dict[str, int] = {
    "lunes": 1,
    "martes": 2,
    "miercoles": 3,
    "jueves": 4,
    "viernes": 5,
    "sabado": 6,
    "domingo": 7,
}
DAY_NAME: dict[int, str] = {
    1: "lunes",
    2: "martes",
    3: "miércoles",
    4: "jueves",
    5: "viernes",
    6: "sábado",
    7: "domingo",
}
MONTHS: dict[str, int] = {
    "enero": 1,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "mayo": 5,
    "junio": 6,
    "julio": 7,
    "agosto": 8,
    "septiembre": 9,
    "setiembre": 9,
    "octubre": 10,
    "noviembre": 11,
    "diciembre": 12,
}

_TIME = re.compile(r"(\d{1,2}):(\d{2})")


@dataclass
class SourceResult:
    """What a source produces: the files to write and a summary for estado.json."""

    files: dict[str, Any]
    summary: dict[str, Any] = field(default_factory=dict)
    #: What could not be downloaded although the rest could: {key: what happened}.
    warnings: dict[str, str] = field(default_factory=dict)


def decode(content: bytes) -> str:
    """Decode UTF-8 (with or without BOM), falling back to Windows-1252."""
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("cp1252")


def clean(text: str | None) -> str:
    """Collapse extra spaces and line breaks."""
    return " ".join((text or "").split())


def strip_accents(text: str) -> str:
    """Remove the accents: 'Río' -> 'Rio'."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def clock(text: str | None) -> str | None:
    """Normalize a time to HH:MM ('5:50' -> '05:50'); None when the text has no time."""
    match = _TIME.search(text or "")
    if not match:
        return None
    hours, minutes = match.groups()
    return f"{int(hours):02d}:{minutes}"


def parse_date(text: Any) -> date | None:
    """The date at the start of an ISO text ('2026-11-10T12:00' works too), or None."""
    try:
        return date.fromisoformat(str(text)[:10])
    except ValueError:
        return None


def today_in_cuenca() -> date:
    return datetime.now(CUENCA_TZ).date()


# Words that the data abbreviates, or writes without accents or in lower case.
ABBREVIATIONS = {
    "sta": "Santa", "sta.": "Santa", "sto": "Santo", "sto.": "Santo", "gral": "General",
    "gral.": "General", "pdte": "Presidente", "pdte.": "Presidente", "cdla": "Ciudadela",
    "cdla.": "Ciudadela", "crnel": "Coronel",
    "crnel.": "Coronel", "cnel.": "Coronel", "univ": "Universidad", "univ.": "Universidad",
    "av": "Av.",
}  # fmt: skip
ACRONYMS = {
    "iess", "ups", "sit", "etapa", "emac", "sas", "uda", "ucuenca", "gad", "ii", "iii",
    "jep", "sri", "ep", "cvs", "s.a.s.", "s/n", "xii", "xiii", "secap", "innfa", "iece", "cedfi",
    "crea",
}  # fmt: skip
ACCENTS = {
    "banos": "Baños", "rio": "Río", "rios": "Ríos", "sayausi": "Sayausí", "joaquin": "Joaquín",
    "jose": "José", "tomas": "Tomás", "ordonez": "Ordóñez", "ordoniez": "Ordóñez",
    "maria": "María",
    "roldos": "Roldós", "tixan": "Tixán", "corazon": "Corazón", "tablon": "Tablón",
    "duran": "Durán",
    "politecnica": "Politécnica", "rocio": "Rocío", "llatcon": "Llatcón", "daran": "Darán",
    "capulies": "Capulíes", "orquideas": "Orquídeas", "carcel": "Cárcel",
    "economicas": "Económicas",
    "davila": "Dávila", "ramirez": "Ramírez", "davalos": "Dávalos", "ines": "Inés", "sion": "Sión",
    "victor": "Víctor", "bolivar": "Bolívar", "simon": "Simón", "cordova": "Córdova",
    "panama": "Panamá", "ramon": "Ramón", "garcia": "García", "martinez": "Martínez",
    "fermin": "Fermín", "union": "Unión", "via": "Vía", "paraiso": "Paraíso", "huayna": "Huayna",
    "capac": "Cápac", "canaris": "Cañaris", "espana": "España", "mexico": "México",
    "americas": "Américas", "heroes": "Héroes", "cesar": "César", "proano": "Proaño",
    "monsenor": "Monseñor", "leon": "León", "batallon": "Batallón",
    # Seen in the bus routes (April 2026).
    "agronomia": "Agronomía", "alarcon": "Alarcón", "alvarez": "Álvarez", "andres": "Andrés",
    "angel": "Ángel", "angeles": "Ángeles", "aragon": "Aragón", "arizaga": "Arízaga",
    "azucar": "Azúcar", "balcon": "Balcón", "bartolome": "Bartolomé", "batan": "Batán",
    "bueran": "Buerán", "caamano": "Caamaño", "cabanas": "Cabañas", "calderon": "Calderón",
    "campina": "Campiña", "canizares": "Cañizares", "carpinteria": "Carpintería",
    "carrion": "Carrión", "caserio": "Caserío", "catolica": "Católica", "catolico": "Católico",
    "cenaculo": "Cenáculo", "ceramica": "Cerámica", "chanchan": "Chanchán", "clinica": "Clínica",
    "colon": "Colón", "compania": "Compañía", "condor": "Cóndor", "convencion": "Convención",
    "cristobal": "Cristóbal", "democrito": "Demócrito", "deposito": "Depósito", "diaz": "Díaz",
    "dragon": "Dragón", "electrica": "Eléctrica", "escandon": "Escandón", "espadana": "Espadaña",
    "estacion": "Estación", "evangelica": "Evangélica", "fabian": "Fabián", "fabrica": "Fábrica",
    "fatima": "Fátima", "ferreteria": "Ferretería", "fruteria": "Frutería",
    "fundacion": "Fundación", "futbol": "Fútbol", "galeria": "Galería", "geologica": "Geológica",
    "gonzalez": "González", "guaman": "Guamán", "herrerias": "Herrerías", "hosteria": "Hostería",
    "iniguez": "Íñiguez", "jadan": "Jadán", "jesus": "Jesús", "jijon": "Jijón",
    "landivar": "Landívar", "linea": "Línea", "machangara": "Machángara", "martin": "Martín",
    "mecanica": "Mecánica", "medico": "Médico", "mejia": "Mejía", "merchan": "Merchán",
    "munoz": "Muñoz", "narvaez": "Narváez", "nino": "Niño", "nunez": "Núñez",
    "pasamaneria": "Pasamanería", "penas": "Peñas", "pequenos": "Pequeños", "pinzon": "Pinzón",
    "plasticos": "Plásticos", "plateria": "Platería", "playon": "Playón", "policia": "Policía",
    "poligono": "Polígono", "porton": "Portón", "pucara": "Pucará", "republica": "República",
    "rincon": "Rincón", "rodriguez": "Rodríguez", "sanchez": "Sánchez", "sebastian": "Sebastián",
    "senor": "Señor", "sintetica": "Sintética", "sofia": "Sofía", "suarez": "Suárez",
    "suenos": "Sueños", "tecnico": "Técnico", "telefonica": "Telefónica",
    "urbanizacion": "Urbanización", "vasquez": "Vásquez", "velez": "Vélez",
    "zoologico": "Zoológico",
    # Seen in the duty pharmacies and the nearby places (December 2026).
    "agustin": "Agustín", "alegria": "Alegría", "almacen": "Almacén", "atencion": "Atención",
    "barabon": "Barabón", "barcenas": "Bárcenas", "benalcazar": "Benalcázar", "canton": "Cantón",
    "chacon": "Chacón", "circunvalacion": "Circunvalación", "dario": "Darío",
    "educacion": "Educación", "electronica": "Electrónica", "espin": "Espín",
    "fernandez": "Fernández", "historico": "Histórico", "lopez": "López",
    "mariategui": "Mariátegui", "menendez": "Menéndez", "moises": "Moisés",
    "montufar": "Montúfar", "nicolas": "Nicolás", "ordoñez": "Ordóñez", "papeleria": "Papelería",
    "pio": "Pío", "principe": "Príncipe", "ruben": "Rubén", "vazquez": "Vázquez",
    # The source sometimes writes Ñ as "NI": ESPANIA, BANIOS.
    "espania": "España", "banios": "Baños", "ingenieria": "Ingeniería",
}  # fmt: skip
_LOWERCASE_WORDS = {"de", "del", "la", "las", "los", "el", "y", "e", "a", "al", "en"}


def fix_encoding(text: str) -> str:
    """Repair texts with a broken encoding ('BaÃ±os' -> 'Baños', 'PROA?O' -> 'PROAÑO')."""
    # A "?" between two letters is an Ñ lost in the export.
    text = re.sub(r"(?<=[A-Z])\?(?=[A-Z])", "Ñ", text)
    text = re.sub(r"(?<=[a-z])\?(?=[a-z])", "ñ", text)
    if "Ã" in text or "Â" in text:
        try:
            return text.encode("cp1252").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            return text
    return text


def polish_word(word: str, is_first: bool) -> str:
    """One word of a proper name: abbreviation expanded, accent restored, acronym in capitals."""
    if "-" in word and len(word) > 2:
        return "-".join(
            polish_word(part, is_first or i > 0) for i, part in enumerate(word.split("-"))
        )
    key = word.lower()
    if key in ABBREVIATIONS:
        return ABBREVIATIONS[key]
    if key in ACRONYMS:
        return key.upper()
    if key in ACCENTS:
        return ACCENTS[key]
    if not is_first and key in _LOWERCASE_WORDS:
        return key
    return key[:1].upper() + key[1:]


def proper_name(text: str) -> str:
    """'STA. MARIA DEL VERGEL' -> 'Santa María del Vergel'; 'IESS' stays an acronym."""
    words = clean(fix_encoding(text or "")).split()
    return fix_typos(" ".join(polish_word(word, i == 0) for i, word in enumerate(words)))
