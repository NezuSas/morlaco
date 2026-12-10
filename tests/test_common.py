import pytest

from morlaco.common import proper_name


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("STA. MARIA DEL VERGEL", "Santa María del Vergel"),
        ("Iess", "IESS"),
        ("Universidad Ups", "Universidad UPS"),
        ("Baguanchi-paccha", "Baguanchi-Paccha"),
        ("TOMAS ORDONIEZ", "Tomás Ordóñez"),
        ("Paccha de BaÃ‘os", "Paccha de Baños"),  # broken encoding
        ("MALL DEL RIO", "Mall del Río"),
        ("el vergel", "El Vergel"),
        ("FEDERICO PROA?O", "Federico Proaño"),  # Ñ lost in the export
        ("AV DE LAS AMERICAS", "Av. de las Américas"),
        ("", ""),
    ],
)
def test_proper_name(text, expected):
    assert proper_name(text) == expected
