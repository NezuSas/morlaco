import json
from datetime import date

from morlaco.sources import el_mercurio, holidays


def article(title, published="2026-09-22T10:00:00", link=None):
    return {
        "date": published,
        "link": link or f"https://elmercurio.com.ec/{abs(hash(title))}/",
        "title": {"rendered": title},
        "excerpt": {"rendered": "<p>Resumen</p>"},
    }


# Real El Mercurio headlines from September to November 2026.
YES = [
    "Presidente Noboa decreta feriado nacional para el viernes 20 de noviembre",
    "Ecuador tendr&#225; tres d&#237;as de descanso obligatorio en noviembre por feriados y "
    "suspensi&#243;n de la jornada laboral",
    "Feriado por la Independencia de Guayaquil: Ecuador tendr&#225; tres d&#237;as de descanso",
    "Noviembre tendr&#225; tres feriados &#191;por qu&#233;?",
]
NO = [
    "IVA baja al 8 % para servicios tur&#237;sticos durante el feriado de noviembre en Ecuador",
    "Cuenca recibe miles de visitantes durante el feriado de noviembre 2026",
    "&#191;C&#243;mo funcionar&#225;n los servicios en Cuenca durante el feriado?",
    "Diabetes: acept&#233; que me amputaran la pierna",
]


def test_recognizes_day_off_notices_by_headline():
    for title in YES:
        assert holidays.is_day_off_notice(el_mercurio.plain_text(title)), title
    for title in NO:
        assert not holidays.is_day_off_notice(el_mercurio.plain_text(title)), title


def test_parse_notes_keeps_the_notices():
    content = json.dumps([article(t) for t in YES + NO]).encode()
    notices = holidays.parse_notes(content)
    assert len(notices) == len(YES)
    assert notices[0]["titulo"].startswith("Presidente Noboa decreta")
    assert notices[0]["publicado"] == "2026-09-22"


def test_pending_neither_reviewed_nor_discarded():
    notices = {"avisos": [
        {"publicado": "2026-11-18", "enlace": "https://a/nuevo"},
        {"publicado": "2026-11-18", "enlace": "https://a/fuente"},
        {"publicado": "2026-11-19", "enlace": "https://a/descartado"},
        {"publicado": "2026-11-10", "enlace": "https://a/viejo"},
    ]}  # fmt: skip
    holiday_list = {
        "metadata": {"revisado": "2026-11-17"},
        "dias": [{"fuente": {"url": "https://a/fuente"}}],
        "descartados": [{"enlace": "https://a/descartado"}],
    }
    assert [a["enlace"] for a in holidays.pending(notices, holiday_list)] == ["https://a/nuevo"]


def test_fetch_merges_the_searches_without_repeats():
    requested = []

    def fake(url):
        requested.append(url)
        return json.dumps([article(YES[0], link="https://elmercurio.com.ec/decreto/")]).encode()

    result = holidays.HolidayNoticesSource(fake, today=lambda: date(2026, 11, 19)).fetch()
    assert len(requested) == len(holidays.SEARCHES)
    assert "after=2026-10-20" in requested[0]
    data = result.files["feriados/avisos.json"]
    assert [a["enlace"] for a in data["avisos"]] == ["https://elmercurio.com.ec/decreto/"]
    assert result.summary == {"avisos": 1}
