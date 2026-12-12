from datetime import date

import pytest

from morlaco.sources import pharmacies

BASE = "https://www.controlsanitario.gob.ec/wp-content/uploads/downloads/2026"

# Rows as the table of ARCSA's PDF returns them: repeated header, merged cells (dates only on
# the first pharmacy of the week) and texts split over two rows.
ROWS = [
    ["FARMACIA", "", "", "CIUDAD", "DIRECCION", "", "", "TELEFONO", "", "FECHA", "", "", "FECHA", ""],
    ["", "", "", "", "", "", "", "", "", "INICIO", "", "", "FINAL", ""],
    ["", "", "", "", "", "", "", "", "", "06:00 AM", "", "", "06:00 AM", ""],
    ["FARMACIAS ECONOMAX", "", "", "CUENCA", "", "CARRETERO: VIA AL VALLE BARRIO:", "", "04222222", "31/10/2026", "", "", "7/11/2023", "", ""],
    ["", "", "", "", "", "VALLE CALLE: CAMINO DEL VALLE SN", "", "", "", "", "", "", "", ""],
    ["FARMACIA SUIZA", "", "", "CUENCA", "CALLE: 1RO DE SEPTIEMBRE S/N CANTON EL PAN", "", "", "968357616", "", "", "", "", "", ""],
    ["", "FARMACIA POPULAR UNIDAS", "", "CUENCA", "", "CALLE: AV RICARDO DURAN S/N 24", "", "072857540", "", "", "", "", "", ""],
    ["", "29", "", "", "", "DE DICIEMBRE", "", "", "", "", "", "", "", ""],
    ["FARMACIA REY DAVID", "", "", "CUENCA", "", "CALLE: AV. ORDOÑEZ LAZO 4-113 EL", "", "4191011", "7/11/2026", "14/11/2026", "", "", "", ""],
    ["", "", "", "", "", "HUANDO", "", "", "", "", "", "", "", ""],
    ["FARMACIA AMIGA", "", "", "PAUTE", "CALLE: SUCRE S/N", "", "", "00000000", "7/11/2026", "14/11/2026", "", "", "", ""],
]  # fmt: skip


def test_list_pdfs_only_azuay_sorted():
    html = f"""
      <a href="{BASE}/10/11.-ARCSA-CZ6-Turno-de-farmacia-AZUAY-NOVIEMBRE-2026.pdf">Azuay</a>
      <a href="{BASE}/09/10.-ARCSA-CZ6-Turno-de-farmacia-AZUAY-OCTUBRE-2026.pdf">Azuay</a>
      <a href="{BASE}/10/11.-ARCSA-CZ6-Turno-de-farmacia-CANAR-NOVIEMBRE-2026.pdf">Cañar</a>
    """
    assert [(year, month) for year, month, _ in pharmacies.list_pdfs(html)] == [
        (2026, 10),
        (2026, 11),
    ]


def test_fix_week():
    assert pharmacies.fix_week((2026, 10, 31), (2023, 11, 7), 2026) == (
        date(2026, 10, 31),
        date(2026, 11, 7),
    )
    # A week that crosses into the next year.
    assert pharmacies.fix_week((2026, 12, 26), (2026, 1, 2), 2027) == (
        date(2026, 12, 26),
        date(2027, 1, 2),
    )
    # The same week in the PDF of January 2027 and in that of December 2026.
    week = (date(2026, 12, 26), date(2027, 1, 2))
    assert pharmacies.fix_week((2026, 12, 26), (2026, 1, 2), 2027, 1) == week
    assert pharmacies.fix_week((2026, 12, 26), (2027, 1, 2), 2026, 12) == week
    assert pharmacies.fix_week((2026, 11, 7), (2026, 12, 30), 2026) is None  # not a week


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("4191011", "+59374191011"),
        ("072857540", "+59372857540"),
        ("981137440", "+593981137440"),
        ("0981137440", "+593981137440"),
        ("00000000", None),
        ("", None),
        ("123", None),
        ("1111111", None),  # filler
        ("098756092", None),  # a mobile and a landline, a digit short
        ("07824681", None),
        ("73702200", "+59373702200"),
    ],
)
def test_dialable_phone(text, expected):
    assert pharmacies.dialable_phone(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("CALLE: VEGA MUÑOZ 6-72 BORRERO", "Vega Muñoz 6-72 y Borrero"),
        ("CALLE: MARISCAL SUCRE SN HERMANO MIGUEL", "Mariscal Sucre y Hermano Miguel"),
        ("CALLE: AV.HURTADO DE MENDOZA 11-73 AV. PASEO DE LOS CANARIS", "Av. Hurtado de Mendoza 11-73 y Av. Paseo de los Cañaris"),
        ("CALLE: BELLA UNION S/N SIN INTERSECCION", "Bella Unión"),
        ("CALLE: NA LARGA NA NA NA 10-81 SANTA TERESITA", "Larga 10-81 y Santa Teresita"),
        # ARCSA does not say the crossing street: the first one stays alone.
        ("BARRIO: EL CARMEN S/N INTERSECCION:S/N", "El Carmen"),
        ("CALLE: CAMINO A MAYANCELA 1 S/N N/A", "Camino a Mayancela 1"),
        ("CALLE: VIA AL VALLE S/N CALLE SN", "Vía al Valle"),
        ("CALLE: CARLOS MARIATEGUI SN SN RUBEN DARIO", "Carlos Mariátegui y Rubén Darío"),
        ("CALLE: MANUEL AGUSTIN LANDIVAR L-4 AV. 10 DE AGOSTO", "Manuel Agustín Landívar L-4 y Av. 10 de Agosto"),
        ("CIUDADELA: TOMEBAMBA CALLE: LAS PRIMICIAS S/N EL ZURRIAGO", "Ciudadela Tomebamba las Primicias y el Zurriago"),
        ("CALLE: YANA URCO EDIFICIO: EDIFICIO S/N ANTISANA", "Yana Urco y Antisana"),
        ("CARRETERO: VIA A SAN BARTOLOME BARRIO: BELLA UNION CALLE: VIA A SAN BARTOLOME S/N SN", "Vía a San Bartolomé Bella Unión"),
    ],
)  # fmt: skip
def test_readable_address(text, expected):
    assert pharmacies.readable_address(text) == expected


def test_table_reader_joins_rows_and_inherits_dates():
    listed = pharmacies.DutyTableReader(2026).read(ROWS)
    names = [p.name for p in listed]
    assert names == [
        "FARMACIAS ECONOMAX",
        "FARMACIA SUIZA",
        "FARMACIA POPULAR UNIDAS 29",
        "FARMACIA REY DAVID",
        "FARMACIA AMIGA",
    ]
    economax, suiza, popular, rey, amiga = listed
    assert economax.address == "CARRETERO: VIA AL VALLE BARRIO: VALLE CALLE: CAMINO DEL VALLE SN"
    assert economax.week == (date(2026, 10, 31), date(2026, 11, 7))  # year 2023 corrected
    assert popular.week == economax.week  # inherits the week (merged cell)
    assert popular.address == "CALLE: AV RICARDO DURAN S/N 24 DE DICIEMBRE"
    assert rey.week == (date(2026, 11, 7), date(2026, 11, 14))
    assert rey.address.endswith("EL HUANDO")
    assert amiga.city == "PAUTE"


def test_table_reader_does_not_take_the_end_of_an_address_for_a_city():
    rows = [
        [
            "FARMACIA SUIZA",
            "CUENCA",
            "CALLE: SUCRE S/N AV.",
            "968357616",
            "5/12/2026",
            "12/12/2026",
        ],
        ["", "GIRON", "", "", "", ""],
        ["FARMACIA SOL", "CUENCA", "CALLE: LARGA S/N", "968357617", "", ""],
    ]
    suiza, sol = pharmacies.DutyTableReader(2026).read(rows)
    assert suiza.address == "CALLE: SUCRE S/N AV. GIRON"
    assert sol.week == suiza.week == (date(2026, 12, 5), date(2026, 12, 12))


def test_group_cuenca_completes_a_phone_the_table_writes_with_prefix():
    week = (date(2026, 12, 5), date(2026, 12, 12))
    listed = [
        pharmacies.ListedPharmacy("CUENCA", f"FARMACIA {i}", "CALLE: SUCRE S/N", phone, week)
        for i, phone in enumerate(["2993100", "022993100", "4191011"])
    ]
    duties, _ = pharmacies.group_cuenca(listed)
    assert [(p["telefono"], p["tel"]) for p in duties[0]["farmacias"]] == [
        ("022993100", "+59322993100"),
        ("022993100", "+59322993100"),
        ("4191011", "+59374191011"),
    ]


def test_group_cuenca_discards_other_cantons():
    listed = pharmacies.DutyTableReader(2026).read(ROWS)
    duties, discarded = pharmacies.group_cuenca(listed)
    assert discarded == 1  # the address of Farmacia Suiza says "CANTON EL PAN"
    assert [(t["inicio"], len(t["farmacias"])) for t in duties] == [
        ("2026-10-31", 2),
        ("2026-11-07", 1),
    ]
    rey = duties[1]["farmacias"][0]
    assert rey == {
        "nombre": "Farmacia Rey David",
        "direccion": "Av. Ordóñez Lasso 4-113 y el Huando",
        "telefono": "4191011",
        "tel": "+59374191011",
    }
    # Paute is not Cuenca.
    assert all(f["nombre"] != "Farmacia Amiga" for t in duties for f in t["farmacias"])


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("FARMACIAS MIA MCU01", "Farmacias Mia"),
        ("FARMCIA CRUZ AZUL CUE TURUHUAYCO", "Farmacia Cruz Azul Turuhuayco"),
        ("POPULAR UNIDAS N:16", "Popular Unidas 16"),
        ("FARMACIA FARMA7", "Farmacia Farma7"),
        ("FARMACIAS MIA MRIC2", "Farmacias Mia"),
        ("FARMACIA POPULAR UNIDAS NÑ 23", "Farmacia Popular Unidas 23"),
        ("FARMACIA SUPERAHORRO S.A.S.", "Farmacia Superahorro S.A.S."),
        ("FARMACIA SANTA INES 2", "Farmacia Santa Inés 2"),
    ],
)
def test_pharmacy_name(text, expected):
    assert pharmacies.pharmacy_name(text) == expected
