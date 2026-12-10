import json
from datetime import date

from morlaco.sources import press, water


def article(title, body, published="2026-11-13T09:00:00", link=None):
    return {
        "date": published,
        "link": link or f"https://elmercurio.com.ec/{abs(hash(title))}/",
        "title": {"rendered": title},
        "excerpt": {"rendered": f"<p>{body[:80]}</p>"},
        "content": {"rendered": f"<p>{body}</p>"},
    }


def test_recognizes_road_closures_by_headline():
    is_notice = press.is_road_closure
    assert is_notice("Este fin de semana habrá cierres de vías en Cuenca")
    assert is_notice("Varias vías de Cuenca se cerrarán este fin de semana")
    assert is_notice(
        "Un tramo de la avenida de las Américas se cerrará esta tarde", "La EMOV de Cuenca informó…"
    )
    assert is_notice("Estos son los cierres viales por el desfile estudiantil en Cuenca")
    # From another city, or without roads, or without Cuenca anywhere.
    assert not is_notice(
        "Ecuador vs Bolivia: así serán los accesos al estadio y cierres viales en Guayaquil"
    )
    assert not is_notice("Gobernador justifica cierres temporales del UPC de Turi", "En Cuenca…")
    assert not is_notice("Habrá cierres de vías por el desfile", "En la capital…")


def test_recognizes_power_cuts_by_headline():
    is_notice = press.is_power_outage
    assert is_notice(
        "Anuncian nuevos cortes de energía por mantenimiento",
        "La Centro Sur informó que en Cuenca…",
    )
    assert is_notice("Cortes de luz complican el tránsito en el centro de Cuenca")
    assert is_notice(
        "Bajos caudales provocan cortes de energía en Azuay y varios sectores de Ecuador"
    )
    # It denies a cut, is from another city, is not about power or does not reach Cuenca.
    assert not is_notice(
        "Noboa ratifica que no habrá cortes de energía en los hogares", "En Cuenca…"
    )
    assert not is_notice("Cortes de luz en Guayaquil por las lluvias", "También en Cuenca…")
    assert not is_notice("Corte Suprema permite reanudar el muro", "La luz verde…")
    assert not is_notice(
        "15 provincias enfrentaron cortes de energía por mantenimiento", "En Pichincha y Guayas…"
    )


def test_read_stores_closures_and_power_cuts_without_repeats():
    closure = article(
        "Este fin de semana habrá cierres de vías en Cuenca",
        "La EMOV informó que el sábado 14 de noviembre de 2026, entre las 08:00 y las 13:00, "
        "se cerrará la avenida Solano.",
    )
    power = article(
        "Anuncian nuevos cortes de energía por mantenimiento",
        "La CentroSur suspenderá el servicio en Cuenca este viernes de 09h00 a 15h00.",
        published="2026-11-12T18:00:00",
    )
    other = article("El Deportivo Cuenca ganó en casa", "Fútbol.")

    def fake(url):
        return json.dumps([closure, power, other]).encode()

    files = press.PressNoticesReader(fake, today=lambda: date(2026, 11, 13)).read()
    assert list(files) == ["movilidad/cierres.json", "luz/avisos.json"]
    (a_closure,) = files["movilidad/cierres.json"]["avisos"]
    assert a_closure["titulo"].startswith("Este fin de semana")
    assert (a_closure["fecha"], a_closure["desde"], a_closure["hasta"]) == (
        "2026-11-14",
        "08:00",
        "13:00",
    )
    assert a_closure["menciona_emov"] is True
    (an_outage,) = files["luz/avisos.json"]["avisos"]
    assert an_outage["menciona_centrosur"] is True
    assert (an_outage["fecha"], an_outage["desde"]) == ("2026-11-13", "09:00")


def test_a_failing_topic_stops_neither_the_other_nor_the_water():
    def fake(url):
        if "energ" in url or "luz" in url or "Centro" in url:
            raise OSError("sin respuesta")
        return b"[]"

    files = press.PressNoticesReader(fake, today=lambda: date(2026, 11, 13)).read()
    assert list(files) == ["movilidad/cierres.json"]
    # And from the water source, the three files come out together.
    result = water.WaterNoticesSource(lambda url: b"[]", lambda: date(2026, 11, 13)).fetch()
    assert list(result.files) == [
        "agua/avisos.json",
        "movilidad/cierres.json",
        "luz/avisos.json",
    ]
