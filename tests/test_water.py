import json
from datetime import date

import pytest

from morlaco.sources import el_mercurio, press, roads, water


def article(title, content, published="2026-10-13T08:18:48", link=None):
    return {
        "date": published,
        "link": link or f"https://elmercurio.com.ec/cuenca/{title[:10]}/",
        "title": {"rendered": title},
        "excerpt": {"rendered": f"<p>{content[:80]}</p>"},
        "content": {"rendered": f"<p>{content}</p>"},
    }


# Real El Mercurio headlines from August to October 2026.
ARTICLES = [
    article(
        "Turi tendr&#225; suspensi&#243;n del servicio de agua potable este martes",
        "ETAPA EP informó que el sector de Turi no tendrá agua de 09:00 a 17:00.",
        link="https://elmercurio.com.ec/cuenca/2026/10/13/agua-turi-corte-etapa-cuenca/",
    ),
    article(
        "Azogues enfrenta racionamientos de agua de 14 horas debido a estiaje",
        "La EMAPAL de Azogues…",
    ),
    article(
        "Cuenca pide al Gobierno agilizar USD 93 millones para proteger el agua",
        "ETAPA y el Municipio…",
    ),
    article("15 provincias enfrentaron cortes de energía por mantenimiento", "Centro Sur y CNEL…"),
    article(
        "Tres sectores de Paccha tendrán corte de agua este jueves",
        "La empresa ETAPA anunció trabajos en la red de Paccha, en Cuenca.",
        published="2026-09-03T10:00:00",
    ),
]


def test_recognizes_water_cut_notices_by_headline():
    assert water.is_outage_notice("Tres sectores de Paccha tendrán corte de agua", "ETAPA informó")
    assert water.is_outage_notice(
        "Este 1 de septiembre habrá cortes de agua en seis sectores de Cuenca"
    )
    # Another canton, another topic or nothing to do with Cuenca.
    assert not water.is_outage_notice("Azogues enfrenta racionamientos de agua", "ETAPA")
    assert not water.is_outage_notice("Cuenca pide fondos para proteger el agua", "ETAPA")
    assert not water.is_outage_notice("Cortes de energía por mantenimiento", "Cuenca")
    assert not water.is_outage_notice("Corte de agua en un barrio", "Una nota sin ciudad")


def test_parse_notes_keeps_only_notices_newest_first():
    notices = water.parse_notes(json.dumps(ARTICLES).encode())
    assert [a["publicado"] for a in notices] == ["2026-10-13", "2026-09-03"]
    turi = notices[0]
    assert turi["titulo"] == "Turi tendrá suspensión del servicio de agua potable este martes"
    assert turi["enlace"].endswith("/agua-turi-corte-etapa-cuenca/")
    assert turi["menciona_etapa"] is True
    assert "<" not in turi["resumen"]


def test_fetch_merges_the_searches_without_repeats():
    requested = []

    def download(url):
        requested.append(url)
        return json.dumps(ARTICLES).encode()

    result = water.WaterNoticesSource(download, today=lambda: date(2026, 11, 10)).fetch()
    # The water searches and, in the same pass, those of road closures, power cuts and highways.
    others = len(press.CLOSURE_SEARCHES) + len(press.POWER_SEARCHES) + len(roads.SEARCHES)
    assert len(requested) == len(water.SEARCHES) + others
    weeks = [url for url in requested if "after=2026-11-09" not in url]
    assert len(requested) - len(weeks) == len(roads.SEARCHES)  # only since yesterday
    assert all("after=2026-10-20" in url for url in weeks)
    data = result.files["agua/avisos.json"]
    assert len(data["avisos"]) == 2  # the same articles in each search count once
    assert result.summary["avisos"] == 2


def test_pending_leaves_out_confirmed_and_discarded():
    notices = {"avisos": [{"enlace": "a"}, {"enlace": "b"}, {"enlace": "c"}]}
    confirmed = {
        "cortes": [{"fuente": {"url": "a"}}],
        "descartados": [{"enlace": "b", "motivo": "otro cantón"}],
    }
    assert water.pending(notices, confirmed) == [{"enlace": "c"}]
    assert water.pending({}, {}) == []


def test_read_schedule_reads_the_day_and_hours_of_the_article():
    body = (
        "ETAPA EP suspenderá el servicio de agua potable este viernes 20 de noviembre de 2026, "
        "entre las 09:00 y las 18:00, por trabajos de interconexión de una nueva tubería."
    )
    assert el_mercurio.read_schedule(body, "2026-11-19") == {
        "fecha": "2026-11-20",
        "desde": "09:00",
        "hasta": "18:00",
    }
    # Without a written date, the "este martes" after the article counts; hours with "h".
    turi = "El sector de Turi no tendrá agua este martes, de 08h00 a 16h30."
    assert el_mercurio.read_schedule(turi, "2026-10-12") == {
        "fecha": "2026-10-13",
        "desde": "08:00",
        "hasta": "16:30",
    }
    # A distant or past date is not the cut's; with nothing to read, everything is None.
    assert (
        el_mercurio.read_schedule("La obra empezó el 3 de marzo de 2025.", "2026-11-19")["fecha"]
        is None
    )
    assert el_mercurio.read_schedule("ETAPA anunció un corte.", "2026-11-19") == {
        "fecha": None,
        "desde": None,
        "hasta": None,
    }
    # At the end of the year, "2 de enero" belongs to the next one.
    assert el_mercurio.read_schedule("Corte el 2 de enero.", "2026-12-30")["fecha"] == "2027-01-02"


def test_read_schedule_reads_every_day_of_a_notice_of_several_days():
    read = el_mercurio.read_schedule
    # The headline joins the days; the article tells them apart, each with its own hours, so
    # there is no telling until what time it is.
    body = (
        "Los dos del sábado 5 de diciembre serán cierres parciales. El del domingo 6 de "
        "diciembre, total. El desfile, entre las 09:00 y 12:00. La pasada, entre las 18:00 y "
        "20:30."
    )
    title = "Las calles que se cerrarán en Cuenca este sábado 5 y domingo 6 de diciembre"
    assert read(body, "2026-12-04", title) == {
        "fecha": "2026-12-05",
        "fecha_fin": "2026-12-06",
        "desde": None,
        "hasta": None,
    }
    # The same hours every day.
    body = "Un cierre para el martes 20 y miércoles 21 de octubre de 2026, de 09:00 a 17:00."
    assert read(body, "2026-10-19") == {
        "fecha": "2026-10-20",
        "fecha_fin": "2026-10-21",
        "desde": "09:00",
        "hasta": "17:00",
    }

    def days(body):
        schedule = read(body, "2026-12-30")
        return schedule["fecha"], schedule.get("fecha_fin")

    assert days("Cierre del 31 de diciembre al 2 de enero.") == ("2026-12-31", "2027-01-02")
    assert days("Desde el lunes 4 de enero, hasta el 9 de enero.") == ("2027-01-04", "2027-01-09")
    # A single day: the end of the closure, two hours, or another article's headline.
    assert days("Se mantendrá hasta el domingo 3 de enero.") == ("2027-01-03", None)
    assert days("Desde las 09:00 a 3 de enero.") == ("2027-01-03", None)
    assert days("Cierre el 2 de enero. Más noticias Qué hacer el 2 y 3 de enero") == (
        "2027-01-02",
        None,
    )


def test_unconfirmed_keeps_a_notice_until_its_last_day():
    notice = {
        "enlace": "a",
        "menciona_etapa": True,
        "fecha": "2026-11-18",
        "fecha_fin": "2026-11-20",
    }
    assert water.unconfirmed({"avisos": [notice]}, {}, date(2026, 11, 20)) == [notice]
    assert water.unconfirmed({"avisos": [notice]}, {}, date(2026, 11, 21)) == []


def test_unconfirmed_keeps_only_pending_current_etapa_notices():
    notice = lambda link, **more: {"enlace": link, "menciona_etapa": True, **more}  # noqa: E731
    notices = {
        "avisos": [
            notice("manana", publicado="2026-11-19", fecha="2026-11-21"),
            notice("hoy", publicado="2026-11-19", fecha="2026-11-20"),
            notice("ayer", publicado="2026-11-18", fecha="2026-11-19"),
            notice("sin-fecha-nuevo", publicado="2026-11-19", fecha=None),
            notice("sin-fecha-viejo", publicado="2026-11-15", fecha=None),
            notice("confirmado", publicado="2026-11-19", fecha="2026-11-21"),
            notice("descartado", publicado="2026-11-19", fecha="2026-11-21"),
            {"enlace": "otro", "menciona_etapa": False, "publicado": "2026-11-19", "fecha": None},
        ]
    }
    confirmed = {
        "cortes": [{"fuente": {"url": "confirmado"}}],
        "descartados": [{"enlace": "descartado"}],
    }
    current = water.unconfirmed(notices, confirmed, date(2026, 11, 20))
    assert [a["enlace"] for a in current] == ["sin-fecha-nuevo", "hoy", "manana"]


@pytest.mark.parametrize(
    "title",
    [
        "Varios sectores de Cuenca no tendrán agua potable este 1 de agosto",
        "ETAPA suspende hoy el servicio de agua potable en dos zonas de Cuenca",
        "18.700 conexiones en Cuenca se quedaron sin agua potable por obstrucción",
        "Turbiedad en la planta de Sústag afecta el servicio de agua en Cuenca",
        "Consumo excesivo obliga a racionar el agua en 13 comunidades de El Valle",
    ],
)
def test_real_headlines_that_were_lost_are_notices(title):
    body = "ETAPA EP informó que en Cuenca se suspenderá el servicio."
    assert water.is_outage_notice(title, body)


def test_a_headline_that_is_not_clear_is_left_for_a_person():
    doubtful = article(
        "Falta de agua lleva a Santa Ana a amenazar con medidas de hecho",
        "En Cuenca, los moradores dicen que llevan un mes sin servicio de agua de ETAPA.",
    )
    other = article("ETAPA invierte en la red de agua de Cuenca", "Nueva tubería.")
    content = json.dumps([doubtful, other]).encode()
    result = water.WaterNoticesSource(lambda _: content, lambda: date(2026, 11, 14)).fetch()
    data = result.files["agua/avisos.json"]
    assert data["avisos"] == []
    assert [note["titulo"] for note in data["dudosos"]] == [doubtful["title"]["rendered"]]
