import pytest

from morlaco.sources import open_data_portal


@pytest.mark.parametrize(
    ("text", "integer_digits", "expected"),
    [
        ("-2.895.956", 1, -2.895956),
        ("-79.014.574", 2, -79.014574),
        ("-2.895956", 1, -2.895956),  # a well-written coordinate is not altered
        ("-2.9", 1, -2.9),
    ],
)
def test_fix_coordinate(text, integer_digits, expected):
    assert open_data_portal.fix_coordinate(text, integer_digits) == pytest.approx(expected)


def test_fix_coordinate_fails_if_empty():
    with pytest.raises(ValueError):
        open_data_portal.fix_coordinate("", 1)


def test_latest_csv():
    package = {
        "resources": [
            {"format": "CSV", "created": "2025-03-01T00:00:00", "url": "viejo"},
            {"format": "ODS", "created": "2026-05-01T00:00:00", "url": "hoja"},
            {"format": "csv", "created": "2026-04-01T00:00:00", "url": "nuevo"},
        ]
    }
    assert open_data_portal.latest_csv(package)["url"] == "nuevo"
    with pytest.raises(ValueError):
        open_data_portal.latest_csv({"name": "vacio", "resources": []})
