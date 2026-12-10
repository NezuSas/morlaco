# Actualizar los datos

El comando `morlaco` descarga las fuentes, escribe `datos/` y dice si hay algo que publicar; GitHub lo corre solo cada día.

| Código | Requisito | Prueba |
|---|---|---|
| UPD-01 | Si una fuente falla, las demás se actualizan igual y el error queda en `estado.json` | `test_updater.py::test_a_failure_does_not_stop_the_others_and_stays_in_the_state` |
| UPD-02 | Una fuente que falla por la red se reintenta una vez al final, dos minutos después; si va bien, no queda como fallo | `test_updater.py::test_a_network_failure_is_retried_at_the_end` |
| UPD-03 | Los errores que no son de red (un 404, un PDF con otro formato) no se reintentan | `test_updater.py::test_errors_that_are_not_from_the_network_are_not_retried` |
| UPD-04 | Son errores de red los de conexión y los del servidor (5xx), no los de los datos | `test_network.py::test_which_errors_come_from_the_network` |
| UPD-05 | El error de una descarga dice qué servidor falló | `test_network.py::test_the_final_error_names_the_server`, `test_an_http_error_keeps_its_code_and_names_the_server` |
| UPD-06 | Cuando una fuente falla, se conserva la fecha de su último dato bueno | `test_updater.py::test_a_failure_keeps_the_last_good_update` |
| UPD-07 | El comando avisa si todo salió bien o si algo falló | `test_updater.py::test_returns_whether_everything_went_well` |
| UPD-08 | Los textos se escriben tal cual, con sus saltos de línea; los archivos binarios, sin tocarlos | `test_updater.py::test_texts_are_written_as_is_with_crlf`, `test_output.py::test_bytes_are_written_as_binary` |
| UPD-09 | Los mapas (GeoJSON) llevan un elemento por línea, para que se vea qué cambió | `test_output.py::test_a_featurecollection_has_one_feature_per_line_and_is_valid_json` |
| UPD-10 | Un archivo puede revisarse antes de publicarlo (así se vigilan las farmacias, ver [`data-review.md`](data-review.md)) | `test_updater.py::test_a_guard_decides_what_is_published_of_a_file` |
| UPD-11 | En cada actualización se rehacen los calendarios de lo anotado a mano y el catálogo | `test_updater.py::test_derived_files_include_the_calendars_of_the_hand_kept_data`, `test_derived_files_are_rebuilt_without_the_hand_kept_data` |
| UPD-12 | Pedir una fuente que no existe es un error de uso y no actualiza nada | `test_cli.py::test_an_unknown_source_is_a_usage_error` |
| UPD-13 | Las claves de las fuentes (`recoleccion`, `luz`…) y su orden no cambian: son públicas | `test_cli.py::test_every_source_is_registered_under_its_public_key` |
| UPD-14 | `morlaco water-notices` lista las notas de cortes de agua que nadie ha revisado, una por línea | `test_cli.py::test_the_water_notices_to_review_are_listed_one_per_line` |

## Qué se publica

`morlaco changes` imprime `yes` o `no`.

| Código | Requisito | Prueba |
|---|---|---|
| PUB-01 | Se publica si cambió algún archivo de datos o de las páginas simples; que solo cambie la hora en `estado.json` no cuenta | `test_changes.py::test_the_time_in_the_state_alone_is_not_a_change`, `test_publish_decision_with_git` |
| PUB-02 | Se publica también si una fuente empieza a fallar o se recupera | `test_changes.py::test_a_source_that_starts_failing_is_a_change` |
| PUB-03 | Con `--always` se publica siempre (la revisión semanal) | `test_changes.py::test_with_nothing_committed_any_source_is_a_change` |
| PUB-04 | El commit dice qué fuentes cambiaron, el resumen de cada una y cuáles fallan | `test_changes.py::test_commit_message` |
| PUB-05 | Si solo cambiaron las páginas, el commit lo dice | `test_changes.py::test_the_commit_title_when_only_the_pages_change` |
| PUB-06 | Los archivos de fuera de `datos/` se cuentan también | `test_changes.py::test_changed_paths_are_relative_to_the_data_folder` |
