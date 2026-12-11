import json
from datetime import date
from pathlib import Path

from morlaco.output import DataReader
from morlaco.pages import SiteBuilder


def _build(data, today):
    return SiteBuilder(DataReader(data), today).build()


def _data(tmp_path, outages=()):
    for folder in ("recoleccion", "farmacias", "manual"):
        (tmp_path / folder).mkdir(parents=True, exist_ok=True)
    zones = [
        {"properties": {"zona": 2, "dias": ["martes", "jueves", "sábado"], "desde": "08:00",
                        "hasta": "12:00", "dia_reciclaje": "jueves"}},
        {"properties": {"zona": 1, "dias": ["lunes", "miércoles", "viernes"], "desde": "20:00",
                        "hasta": "24:00", "dia_reciclaje": "miércoles"}},
    ]  # fmt: skip
    shift = lambda begin, end, name: {  # noqa: E731
        "inicio": begin,
        "fin": end,
        "farmacias": [{"nombre": name, "direccion": "Bolívar y Borrero",
                       "telefono": "072222222", "tel": "+59372222222"}],
    }  # fmt: skip
    write = lambda path, obj: (tmp_path / path).write_text(json.dumps(obj), encoding="utf-8")  # noqa: E731
    write("recoleccion/zonas.geojson", {"features": zones})
    write("farmacias/turnos.json", {
        "metadata": {"pdfs": ["https://www.controlsanitario.gob.ec/turnos.pdf"]},
        "turnos": [shift("2026-11-07", "2026-11-14", "Farmacia Uno"),
                   shift("2026-11-14", "2026-11-21", "Farmacia Dos")],
    })  # fmt: skip
    write("manual/agua.json", {"cortes": list(outages)})
    return tmp_path


def test_zone_pages_in_both_languages(tmp_path):
    done = _build(_data(tmp_path), date(2026, 11, 10))
    es = done["info/basura-zona-1.html"]
    assert "los lunes, miércoles y viernes, de 20:00 a medianoche" in es
    assert "<title>Horario de la basura en la zona 1 de Cuenca | Cuenca Hoy</title>" in es
    assert '"@type": "FAQPage"' in es
    assert 'href="basura-zona-2.html"' in es and 'href="basura-zona-1.html"' not in es
    assert "info/img/zona-1.png" in es
    assert (
        'hreflang="en" href="https://nezusas.github.io/morlaco/web/info/en/basura-zona-1.html"'
        in es
    )
    assert "los martes, jueves y sábados" in done["info/basura-zona-2.html"]
    en = done["info/en/basura-zona-1.html"]
    assert "Mondays, Wednesdays and Fridays, 20:00 to midnight" in en
    assert "info/img/zona-1-en.png" in en
    assert '<html lang="en">' in en and 'href="../../css/pages.css"' in en


def test_pharmacies_on_duty_today_and_the_next_shift(tmp_path):
    done = _build(_data(tmp_path), date(2026, 11, 10))
    es = done["info/farmacias-de-turno.html"]
    assert "Del sábado 7 de noviembre al sábado 14 de noviembre" in es
    assert "Farmacia Uno" in es and "Farmacia Dos" in es
    assert 'href="tel:+59372222222"' in es
    assert ">07 222 2222</a>" in es
    without_shift = _build(tmp_path, date(2026, 12, 1))
    assert "todavía no ha publicado" in without_shift["info/farmacias-de-turno.html"]
    assert "Farmacia Uno" not in without_shift["info/farmacias-de-turno.html"]


def test_only_the_water_cuts_to_come(tmp_path):
    outage = {"fecha": "2026-11-12", "desde": "08:00", "hasta": "16:00",
             "es": {"sectores": "Totoracocha"}, "en": {"sectores": "Totoracocha area"},
             "fuente": {"nombre": "El Mercurio", "url": "https://elmercurio.com.ec/x"}}  # fmt: skip
    old = {**outage, "fecha": "2026-11-01", "es": {"sectores": "Yanuncay"}}
    done = _build(_data(tmp_path, [outage, old]), date(2026, 11, 10))
    assert "jueves 12 de noviembre, de 08:00 a 16:00" in done["info/cortes-de-agua.html"]
    assert "Yanuncay" not in done["info/cortes-de-agua.html"]
    assert "Totoracocha area" in done["info/en/cortes-de-agua.html"]
    empty = _build(_data(tmp_path), date(2026, 11, 10))
    assert "No hay cortes de agua anunciados" in empty["info/cortes-de-agua.html"]


def test_sitemap(tmp_path):
    sitemap = _build(_data(tmp_path), date(2026, 11, 10))["../sitemap.xml"]
    assert "<loc>https://nezusas.github.io/morlaco/web/</loc>" in sitemap
    assert "<loc>https://nezusas.github.io/morlaco/web/info/</loc>" in sitemap
    assert "<loc>https://nezusas.github.io/morlaco/web/info/en/basura-zona-2.html</loc>" in sitemap
    assert sitemap.count("<url>") == 4 + 2 * (1 + 2 + 2)


def test_writing_leaves_the_sitemap_next_to_web(tmp_path):
    data = _data(tmp_path / "datos")
    web = tmp_path / "web"
    SiteBuilder(DataReader(data), date(2026, 11, 10)).write(web)
    assert (web / "info" / "en" / "cortes-de-agua.html").exists()
    assert (tmp_path / "sitemap.xml").exists()


def test_every_zone_has_its_share_image():
    root = Path(__file__).resolve().parents[1]
    zones = json.loads((root / "datos/recoleccion/zonas.geojson").read_text(encoding="utf-8"))
    for zone in zones["features"]:
        for suffix in ("", "-en"):
            image = root / f"web/info/img/zona-{zone['properties']['zona']}{suffix}.png"
            assert image.exists(), image


def test_unconfirmed_water_cuts_are_shown_as_such(tmp_path):
    data = _data(tmp_path)
    notice = {
        "publicado": "2026-11-09",
        "titulo": "Suspensión de agua potable este miércoles en Totoracocha",
        "enlace": "https://elmercurio.com.ec/cuenca/nota/",
        "resumen": "ETAPA EP suspenderá el servicio.",
        "menciona_etapa": True,
        "fecha": "2026-11-11",
        "desde": "09:00",
        "hasta": "18:00",
    }
    (data / "agua").mkdir(exist_ok=True)
    (data / "agua" / "avisos.json").write_text(json.dumps({"avisos": [notice]}), encoding="utf-8")
    es = _build(data, date(2026, 11, 10))["info/cortes-de-agua.html"]
    assert "Posibles cortes, por confirmar" in es
    assert "miércoles 11 de noviembre, de 09:00 a 18:00" in es
    assert 'href="https://elmercurio.com.ec/cuenca/nota/"' in es
    assert "No hay cortes de agua anunciados" not in es
    # Once its date has passed it is no longer shown and the usual message comes back.
    after = _build(data, date(2026, 11, 12))["info/cortes-de-agua.html"]
    assert "por confirmar" not in after and "No hay cortes de agua anunciados" in after


def test_the_day_the_shift_changes_both_are_shown(tmp_path):
    page = _build(_data(tmp_path), date(2026, 11, 14))["info/farmacias-de-turno.html"]
    assert page.index("Farmacia Uno") < page.index("Farmacia Dos")
    assert 'data-until="2026-11-14T06:00:00-05:00"' in page
    assert "todavía no ha publicado" not in page
    last = _build(tmp_path, date(2026, 11, 21))["info/farmacias-de-turno.html"]
    assert "Farmacia Dos" in last and "todavía no ha publicado" in last


def test_a_zone_offers_to_subscribe_to_its_calendar(tmp_path):
    page = _build(_data(tmp_path), date(2026, 11, 10))["info/basura-zona-1.html"]
    address = "nezusas.github.io/morlaco/datos/recoleccion/calendarios/zona-1.ics"
    assert f'href="webcal://{address}"' in page
    assert "https://calendar.google.com/calendar/r?cid=webcal%3A%2F%2Fnezusas" in page


def test_pages_carry_the_name_of_the_app_and_the_size_of_their_image(tmp_path):
    pages = _build(_data(tmp_path), date(2026, 11, 10))
    for path, page in pages.items():
        if path.endswith(".html"):
            assert "| Cuenca Hoy</title>" in page and "| Morlaco" not in page
    assert 'og:image:height" content="640"' in pages["info/basura-zona-1.html"]
    assert 'og:image:height" content="630"' in pages["info/cortes-de-agua.html"]
