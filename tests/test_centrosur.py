import json
import urllib.error
from datetime import date
from pathlib import Path

import pymupdf
import pytest

from morlaco.sources import centrosur

PDF = (Path(__file__).parent / "fixtures" / "centrosur_2026_julio_08PF.pdf").read_bytes()
BASE = "https://www.centrosur.gob.ec/wp-content/uploads/documentospdf/SuspensionesProgramadas"


def test_list_pdfs_without_repeats_or_fragments():
    html = f"""
      <iframe src="{BASE}/2026_julio_06PF.pdf#scrollbar=1&amp;toolbar=1"></iframe>
      <iframe src="{BASE}/2026_julio_06PF.pdf#scrollbar=1"></iframe>
      <a href="/wp-content/uploads/documentospdf/SuspensionesProgramadas/2026_julio_07PF.pdf">
      <a href="{BASE.replace("Suspensiones", "Otras")}/nada.pdf">
    """
    assert centrosur.list_pdfs(html) == [
        f"{BASE}/2026_julio_06PF.pdf",
        f"{BASE}/2026_julio_07PF.pdf",
    ]


def test_dates():
    assert centrosur.date_from_filename(f"{BASE}/2026_julio_08PF.pdf") == date(2026, 7, 8)
    assert centrosur.date_from_filename(f"{BASE}/2026_setiembre_1PF.pdf") == date(2026, 9, 1)
    assert centrosur.date_from_filename(f"{BASE}/2026_julio_32PF.pdf") is None
    assert centrosur.date_from_text("Miércoles 08 de julio de 2026") == date(2026, 7, 8)
    assert centrosur.date_from_text("sin fecha") is None


def test_parse_real_pdf():
    publication = centrosur.parse_pdf(PDF)
    assert publication["fecha"] == "2026-07-08"
    outages = publication["cortes"]
    assert len(outages) == 11
    assert outages[0] == {
        "alimentador": "1423",
        "direccion": "SANTA MARIANITA",
        "desde": "10:00",
        "hasta": "13:00",
        "trabajo": "Gestion de vegetacion y recalibrado",
    }
    # Line breaks inside a cell are joined into a single text.
    assert all("\n" not in c["trabajo"] for c in outages)
    assert all(c["desde"] and c["hasta"] for c in outages)


def test_fetch_sorts_by_date_and_flags_the_last_one():
    html = f'<iframe src="{BASE}/2026_julio_08PF.pdf"></iframe>'.encode()

    def fake(url):
        return html if url == centrosur.PAGE else PDF

    result = centrosur.PowerCutsSource(fake).fetch()
    data = result.files["luz/suspensiones.json"]
    assert data["metadata"]["ultima_publicacion"] == "2026-07-08"
    assert data["publicaciones"][0]["pdf"] == f"{BASE}/2026_julio_08PF.pdf"
    assert result.summary == {
        "publicaciones": 1,
        "cortes": 11,
        "ultima_publicacion": "2026-07-08",
        "pdfs_no_disponibles": 0,
        "otras_publicaciones": 0,
        "otras_mencionan_cuenca": 0,
    }
    # Without the new page or the API (here they return a PDF), the error is noted and it goes on.
    assert data["otras_publicaciones"] == []
    assert data["metadata"]["otras_publicaciones_error"]


def _http_error(url, code):
    return urllib.error.HTTPError(url, code, "error", None, None)


def test_fetch_skips_pdfs_that_no_longer_exist():
    broken = f"{BASE}/2026_marzo_22PF.pdf"
    html = f'<a href="{broken}"></a><a href="{BASE}/2026_julio_08PF.pdf"></a>'.encode()

    def fake(url):
        if url == centrosur.PAGE:
            return html
        if url == broken:
            raise _http_error(url, 404)
        return PDF

    result = centrosur.PowerCutsSource(fake).fetch()
    data = result.files["luz/suspensiones.json"]
    assert data["metadata"]["pdfs_no_disponibles"] == [broken]
    assert result.summary["publicaciones"] == 1


def test_fetch_does_not_hide_server_errors():
    html = f'<a href="{BASE}/2026_julio_08PF.pdf"></a>'.encode()

    def fake(url):
        if url == centrosur.PAGE:
            return html
        raise _http_error(url, 503)

    with pytest.raises(urllib.error.HTTPError):
        centrosur.PowerCutsSource(fake).fetch()


def _poster(text):
    """A one-page PDF with that text, like Centro Sur's posters."""
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((40, 60), text, fontsize=9)
    content = document.tobytes()
    document.close()
    return content


UPLOADS = "https://www.centrosur.gob.ec/wp-content/uploads"
MORONA_POSTER = _poster(
    "CANTON: SANTIAGO / MENDEZ\nSABADO 17 DE OCTUBRE DE 2026\n"
    "MANTENIMIENTOS DE CONTINGENCIA\n03:00 a 06:00 MANTENIMIENTO DE ESTRUCTURAS\n"
    "A LO LARGO DE LA TRONCAL AMAZONICA"
)
CUENCA_POSTER = _poster(
    "CANTON: CUENCA\nMARTES 17 DE NOVIEMBRE DE 2026\nCORTES PROGRAMADOS\n"
    "08:00 a 12:00 BARRIO TOTORACOCHA"
)
INDUSTRIES_LIST = _poster("NOMBRE DEL ABONADO CUENTA CONTRATO\nCERAMICA RIALTO S.A. 200003841232")


def test_read_poster():
    assert centrosur.read_poster(MORONA_POSTER) == {
        "fecha": "2026-10-17",
        "provincias": ["Morona Santiago"],
        "menciona_cuenca": False,
    }
    cuenca = centrosur.read_poster(CUENCA_POSTER)
    assert cuenca["menciona_cuenca"] and cuenca["provincias"] == ["Azuay"]
    # A list without hours is not a timetable of cuts.
    assert centrosur.read_poster(INDUSTRIES_LIST) is None


def test_recent_poster_candidates_from_the_page_and_the_api():
    html = (
        f'<a href="{UPLOADS}/2026/10/Mesa-de-trabajo-1.pdf">Mantenimientos</a>'
        f'<a href="{UPLOADS}/2026/05/Politicas-BID.pdf">Menú</a>'
    )
    media = [
        {"date": "2026-11-09T14:30:48", "source_url": f"{UPLOADS}/2026/11/Informe.pdf",
         "title": {"rendered": "Informe CentroSur 2026"}},
        {"date": "2026-10-16T20:00:14", "source_url": f"{UPLOADS}/2026/10/Mantenimientos-17.pdf",
         "title": {"rendered": "Mantenimientos-17-de-octubre"}},
    ]  # fmt: skip
    assert centrosur.poster_candidates(html, media, date(2026, 11, 10)) == [
        f"{UPLOADS}/2026/10/Mantenimientos-17.pdf",
        f"{UPLOADS}/2026/10/Mesa-de-trabajo-1.pdf",
    ]


def test_fetch_includes_the_loose_posters():
    cuts_html = f'<a href="{BASE}/2026_julio_08PF.pdf"></a>'.encode()
    posters_html = (
        f'<a href="{UPLOADS}/2026/11/Cortes-17-noviembre.pdf"></a>'
        f'<a href="{UPLOADS}/2026/10/Clientes-Industriales.pdf"></a>'
    ).encode()
    media = [{"date": "2026-10-16T20:00:14", "source_url": f"{UPLOADS}/2026/10/Mantenimientos.pdf",
               "title": {"rendered": "Mantenimientos-17-de-octubre"}}]  # fmt: skip
    responses = {
        centrosur.PAGE: cuts_html,
        centrosur.POSTERS_PAGE: posters_html,
        centrosur.MEDIA_API: "﻿".encode()
        + json.dumps(media).encode(),  # with BOM, like the real one
        f"{UPLOADS}/2026/11/Cortes-17-noviembre.pdf": CUENCA_POSTER,
        f"{UPLOADS}/2026/10/Clientes-Industriales.pdf": INDUSTRIES_LIST,
        f"{UPLOADS}/2026/10/Mantenimientos.pdf": MORONA_POSTER,
    }
    result = centrosur.PowerCutsSource(
        lambda url: responses.get(url, PDF), today=lambda: date(2026, 11, 10)
    ).fetch()
    data = result.files["luz/suspensiones.json"]
    assert [(p["fecha"], p["menciona_cuenca"]) for p in data["otras_publicaciones"]] == [
        ("2026-11-17", True),
        ("2026-10-17", False),
    ]
    assert data["metadata"]["otras_publicaciones_error"] is None
    assert result.summary["otras_mencionan_cuenca"] == 1
