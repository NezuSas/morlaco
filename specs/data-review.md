# Revisión de los datos

Cada día se busca lo que se está quedando viejo y se lista en el aviso «Datos por revisar» de GitHub, para que una persona actúe a tiempo.

## Qué se revisa

| Código | Requisito | Prueba |
|---|---|---|
| REV-01 | Con todo al día no se pide nada | `test_review_report.py::test_with_everything_up_to_date_it_asks_for_nothing` |
| REV-02 | Avisa si los turnos de farmacias se acaban en 7 días o menos, o si no hay ninguno | `test_review_report.py::test_warns_about_what_expires_and_pharmacies_running_out`, `test_a_failing_source_and_no_pharmacy_shifts` |
| REV-03 | Avisa si un cambio de línea de bus o el aviso de feriados de la basura vence en 14 días o menos. Los cambios de línea del mismo día van juntos y los vencidos no cuentan | `test_review_report.py::test_notices_for_the_same_day_go_together_and_expired_ones_do_not_count` |
| REV-04 | Avisa si una fuente falla, con la fecha de su último dato bueno | `test_review_report.py::test_a_failing_source_and_no_pharmacy_shifts` |
| REV-05 | Buses y movilidad, que fallan a menudo y cambian poco, no se avisan mientras su último dato bueno tenga como mucho 21 y 7 días | `test_review_report.py::test_buses_that_do_not_download_warn_only_after_three_weeks`, `test_failures_are_tolerated_only_with_tolerance_and_recent_data` |
| REV-06 | Avisa si la lista de feriados se acaba en 30 días o menos, o está vacía | `test_review_report.py::test_warns_when_the_holiday_list_runs_out` |
| REV-07 | Avisa si un feriado está a 5 días o menos y no dice qué servicios cambian | `test_review_report.py::test_warns_if_a_close_holiday_does_not_say_what_changes` |
| REV-08 | Avisa de las notas de prensa que anuncian un día de descanso y nadie ha revisado | `test_review_report.py::test_warns_about_unreviewed_day_off_articles` |
| REV-09 | Avisa si el GTFS falta o tiene problemas | `test_review_report.py::test_warns_if_the_gtfs_has_problems_or_is_missing` |
| REV-10 | Si se le da el informe del validador oficial de GTFS, avisa de sus errores o de que no se pudo ejecutar | `test_review_report.py::test_reads_the_official_validator_report_when_given` |
| REV-11 | Avisa si un dato a mano lleva más de 90 días sin revisarse | `test_review_report.py::test_notices_for_the_same_day_go_together_and_expired_ones_do_not_count` |
| REV-12 | El aviso es una lista de tareas | `test_review_report.py::test_warns_about_what_expires_and_pharmacies_running_out`, `test_cli.py::test_the_review_prints_a_task_list` |
| REV-140 | Se avisa si a una fuente le falta una parte por dos días (21 el mapa del Municipio). | `test_review_report.py::test_a_source_that_comes_incomplete_for_days_is_reported` |
| REV-141 | Las notas dudosas de los últimos días salen en el aviso para que alguien las lea. | `test_review_report.py::test_doubtful_press_notes_are_reported_for_a_few_days` |
| REV-142 | Lo que se hizo una sola vez a mano (`manual/revisiones.json`) se recuerda cuando le toca. | `test_review_report.py::test_what_was_done_by_hand_once_is_remembered` |

## Farmacias de OpenStreetMap

Cualquiera puede editar OpenStreetMap: la lista nueva se compara con la publicada. Lo anterior a la fecha `revisado` de `datos/manual/farmacias.json` cuenta como revisado.

| Código | Requisito | Prueba |
|---|---|---|
| PHW-01 | La primera vez, la lista se publica tal cual | `test_pharmacy_watch.py::test_the_first_time_it_is_published_as_is` |
| PHW-02 | Las farmacias nuevas, quitadas o cambiadas se anotan y se acumulan hasta que alguien las revisa | `test_pharmacy_watch.py::test_notes_what_was_added_removed_and_changed` |
| PHW-03 | Más de 20 farmacias nuevas de golpe no se publican hasta revisarlas; una vez aceptadas, se publican y no se vuelven a avisar | `test_pharmacy_watch.py::test_the_limit_holds_what_comes_all_at_once_until_reviewed` |
| PHW-04 | Más de 20 farmacias quitadas de golpe tampoco se quitan hasta revisarlas | `test_pharmacy_watch.py::test_a_mass_removal_is_held_too` |
| PHW-05 | El aviso enlaza cada farmacia en OpenStreetMap y desaparece al poner la fecha de revisión | `test_pharmacy_watch.py::test_the_points_of_the_review` |
| PHW-06 | La actualización y la revisión diaria usan la misma vigilancia | `test_pharmacy_watch.py::test_the_daily_review_and_the_update_use_the_watch` |

## Datos a mano

| Código | Requisito | Prueba |
|---|---|---|
| MAN-01 | Los cortes de agua tienen fecha, horario, sectores en los dos idiomas y fuente | `test_manual.py::test_water_cuts_are_complete_and_have_a_source` |
| MAN-02 | Los feriados están en orden, sin repetir, en los dos idiomas y con su fuente | `test_manual.py::test_holidays_are_complete_sorted_and_have_a_source` |
| MAN-03 | Lo de la basura (feriados, dónde llevar cada cosa, regla rural) va en los dos idiomas y con su fuente | `test_manual.py::test_garbage_holidays_have_a_source_and_an_expiry_date`, `test_garbage_drop_off_places_are_complete_in_both_languages`, `test_garbage_rural_rule_in_both_languages_with_a_source` |
| MAN-04 | El pasaje, los cambios de líneas y la frecuencia del tranvía tienen valores razonables y fuente | `test_manual.py::test_fares_have_a_source_and_sensible_values`, `test_line_notices_are_complete_in_both_languages`, `test_line_notices_name_existing_lines`, `test_tram_frequency` |
| MAN-06 | Los textos en inglés usan el inglés de Estados Unidos y las horas van con am/pm | `test_manual.py::test_the_english_is_american` |
| MAN-05 | Los lugares conocidos caen en Cuenca y tienen su elemento de OpenStreetMap | `test_manual.py::test_known_places_are_in_cuenca_and_have_their_osm_element` |
| MAN-140 | Cada aviso de la ciudad (`manual/avisos.json`) tiene fechas en orden, tipo, texto en los dos idiomas y su fuente | `test_manual.py::test_city_notices_are_complete_and_have_a_source` |
| MAN-141 | Cada teléfono de hospital (`manual/hospitales.json`) tiene su fuente y es de un hospital publicado | `test_manual.py::test_hospital_phones_have_a_source_and_their_hospital` |
