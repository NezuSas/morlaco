import json
from datetime import date

from morlaco.sources import el_mercurio, press, water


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
    # The water searches and, in the same pass, those of road closures and power cuts.
    others = len(press.CLOSURE_SEARCHES) + len(press.POWER_SEARCHES)
    assert len(requested) == len(water.SEARCHES) + others
    assert all("after=2026-10-20" in url for url in requested)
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
