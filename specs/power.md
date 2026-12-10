# Cortes de luz

Publicar los cortes programados de la Centro Sur por dirección, y decir de cuándo es su última publicación.

Código: `sources/centrosur.py` (`PowerCutsSource`). Pruebas: `tests/test_centrosur.py`. Los avisos de prensa están en
[water-and-press.md](water-and-press.md).

| Código | Requisito | Prueba |
|---|---|---|
| POW-01 | Se leen los PDF de suspensiones que enlaza la página, cada uno una sola vez. | `test_list_pdfs_without_repeats_or_fragments` |
| POW-02 | La fecha de un PDF sale de su texto o, si no la trae, del nombre del archivo. | `test_dates` |
| POW-03 | De cada corte se publica el alimentador, la dirección, el inicio, el fin y el trabajo. | `test_parse_real_pdf` |
| POW-04 | Los datos dicen cuál es la última fecha publicada, para saber si están al día. | `test_fetch_sorts_by_date_and_flags_the_last_one` |
| POW-05 | Un PDF enlazado que ya no existe se anota y se sigue con los demás. | `test_fetch_skips_pdfs_that_no_longer_exist` |
| POW-06 | Si el servidor falla, la fuente falla: no se oculta el error. | `test_fetch_does_not_hide_server_errors` |
| POW-07 | De los carteles sueltos se dice el día, las provincias y si mencionan a Cuenca; un PDF sin horarios no cuenta. | `test_read_poster` |
| POW-08 | Los carteles se buscan en la página de programación y en la biblioteca del sitio, entre los PDF de los últimos 60 días. | `test_recent_poster_candidates_from_the_page_and_the_api`, `test_fetch_includes_the_loose_posters` |
| POW-09 | Si los carteles fallan, se anota el error y los cortes se publican igual. | `test_fetch_sorts_by_date_and_flags_the_last_one` |
