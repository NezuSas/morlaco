import json
from collections import Counter
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from morlaco.sources import parishes

PUBLISHED = Path(__file__).parent.parent / "datos" / "ciudad" / "parroquias.geojson"


def border(*points, role="outer"):
    geometry = [{"lon": lon, "lat": lat} for lon, lat in points]
    return {"type": "way", "role": role, "geometry": geometry}


def response(changes=None, without=()):
    """Every parish as a square of two stretches, the second one drawn backwards."""
    elements = []
    for i, (id_, parish) in enumerate(parishes.PARISHES.items()):
        x = -79.5 + i / 100
        members = [
            border((x, -2.9), (x + 0.01, -2.9), (x + 0.01, -2.89)),
            border((x, -2.9), (x, -2.89), (x + 0.01, -2.89)),
            {"type": "node", "role": "admin_centre", "lon": x, "lat": -2.9},
        ]
        relation = {"type": "relation", "id": id_, "tags": {"name": parish.name}}
        relation["members"] = members
        relation.update((changes or {}).get(parish.name, {}))
        if parish.name not in without:
            elements.append(relation)
    return json.dumps({"elements": elements}).encode()


def test_every_parish_comes_out_with_its_closed_outline():
    data = parishes.parse_parishes(response({"Machángara": {"tags": {}}}))
    kinds = {f["properties"]["nombre"]: f["properties"]["tipo"] for f in data["features"]}
    assert Counter(kinds.values()) == {"urbana": 15, "rural": 21}
    # Machángara has no name in OpenStreetMap, and Ricaurte is tagged as if it were urban.
    assert (kinds["Machángara"], kinds["Ricaurte"]) == ("urbana", "rural")
    for feature in data["features"]:
        (ring,) = feature["geometry"]["coordinates"]
        assert feature["geometry"]["type"] == "Polygon"
        assert len(ring) == 5 and ring[0] == ring[-1]


def test_fetch_asks_only_for_the_parishes_of_cuenca():
    requested = []

    def fake(url):
        requested.append(url)
        return response()

    result = parishes.ParishesSource(fake).fetch()
    query = parse_qs(urlparse(requested[0]).query)["data"][0]
    assert "3842961" in query and "out geom" in query
    assert list(result.files) == ["ciudad/parroquias.geojson"]
    assert result.summary == {"urbanas": 15, "rurales": 21}


def test_a_parish_in_two_parts_keeps_both():
    square = [(-79.0, -3.0), (-79.0, -2.99), (-78.99, -2.99), (-79.0, -3.0)]
    far = [(lon, lat + 0.1) for lon, lat in square]
    data = parishes.parse_parishes(response({"Turi": {"members": [border(*square), border(*far)]}}))
    turi = next(f for f in data["features"] if f["properties"]["nombre"] == "Turi")
    assert turi["geometry"]["type"] == "MultiPolygon"
    assert len(turi["geometry"]["coordinates"]) == 2


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (response(without=["Sucre"]), "Sucre"),
        (response({"Monay": {"tags": {"name": "Otro lugar"}}}), "Otro lugar"),
        (response({"Turi": {"members": [border((-79.0, -2.9), (-79.1, -2.9))]}}), "no se cierra"),
        (response({"Turi": {"members": []}}), "sin contorno"),
        (response({"Turi": {"members": [border((-79, -3), (-79, -2), role="inner")]}}), "papel"),
    ],
)
def test_nothing_is_published_when_an_outline_is_missing_or_broken(content, message):
    with pytest.raises(ValueError, match=message):
        parishes.parse_parishes(content)


def _contains(feature, lon, lat):
    inside = False
    geometry = feature["geometry"]
    polygons = geometry["coordinates"]
    for (ring,) in [polygons] if geometry["type"] == "Polygon" else polygons:
        for (x1, y1), (x2, y2) in zip(ring, ring[1:], strict=False):
            if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
                inside = not inside
    return inside


@pytest.mark.data
def test_the_published_outlines_cover_the_city_without_overlapping():
    features = json.loads(PUBLISHED.read_text(encoding="utf-8"))["features"]
    assert PUBLISHED.stat().st_size < 250_000
    # A grid over the city: each point belongs to exactly one parish.
    for i in range(60):
        for j in range(60):
            lon, lat = -79.08 + i * 0.00251, -2.955 + j * 0.00177
            found = [f["properties"]["nombre"] for f in features if _contains(f, lon, lat)]
            assert len(found) == 1, (lon, lat, found)


@pytest.mark.parametrize(
    ("lon", "lat", "parish"),
    [
        (-79.00455, -2.89737, "El Sagrario"),  # Parque Calderón
        (-78.98268, -2.89136, "Totoracocha"),
        (-79.01999, -2.94634, "Turi"),
        (-78.9596, -2.85554, "Ricaurte"),
    ],
)
@pytest.mark.data
def test_the_published_outlines_tell_the_parish_of_a_place(lon, lat, parish):
    features = json.loads(PUBLISHED.read_text(encoding="utf-8"))["features"]
    assert [f["properties"]["nombre"] for f in features if _contains(f, lon, lat)] == [parish]


@pytest.mark.parametrize(
    ("name", "lat", "lon"),
    [
        # El Mercurio, 10 September 2026: Las Orquídeas and Av. del Toril, in Hermano Miguel.
        ("Hermano Miguel", -2.86521, -78.98891),
        # El Mercurio (?p=1284554): Los Ángeles, along Av. de los Migrantes, in Machángara.
        ("Machángara", -2.85135, -78.98131),
    ],
)
@pytest.mark.data
def test_the_two_unnamed_outlines_match_what_the_press_says(name, lat, lon):
    data = json.loads(PUBLISHED.read_text(encoding="utf-8"))
    (ring,) = next(
        f["geometry"]["coordinates"] for f in data["features"] if f["properties"]["nombre"] == name
    )
    crossings = [
        (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1
        for (x1, y1), (x2, y2) in zip(ring, ring[1:], strict=False)
    ]
    assert sum(crossings) % 2 == 1
