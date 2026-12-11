# Horarios de buses (GTFS)

Arma y revisa el archivo GTFS de los buses urbanos, que usan las aplicaciones de transporte.

## Armado

| Código | Requisito | Prueba |
|---|---|---|
| GTF-01 | El archivo dice cada cuánto pasa cada línea, en los días que tiene servicio. | `test_build_makes_a_frequency_based_feed` |
| GTF-02 | Las paradas van en orden y el tiempo entre ellas se estima a 15 km/h. | `test_build_orders_the_stops_and_estimates_the_times` |
| GTF-03 | Dos terminales cercanas con el mismo nombre son una sola parada; si están lejos, son dos. | `test_build_shares_nearby_terminals_and_skips_unused_stops`, `test_far_terminals_with_the_same_name_are_different_stops` |
| GTF-04 | Solo salen las paradas a 25 m o menos del recorrido. | `test_build_shares_nearby_terminals_and_skips_unused_stops` |
| GTF-05 | Dos paradas a menos de 60 m quedan en una. | `test_two_stops_half_a_block_apart_become_one` |
| GTF-06 | Si una línea tiene dos trazados con el mismo sentido, se reparten según su destino. | `test_choose_shapes_splits_two_inbound_shapes_by_destination` |
| GTF-07 | Si el horario y el trazado llaman al revés a los sentidos, se corrige. | `test_choose_shapes_swaps_directions_when_the_csv_names_them_backwards` |
| GTF-08 | Si al horario le falta el origen o el destino, se toma del trazado. | `test_endpoints_fill_in_what_is_missing_from_the_shape` |
| GTF-09 | Los nombres de empresas y paradas se escriben bien. | `test_company_name`, `test_stop_name_drops_calle_before_avenida`, `test_stop_name_keeps_house_numbers_and_road_forks` |
| GTF-10 | El ZIP no cambia si no cambian los datos, en Windows ni en Linux. | `test_to_zip_does_not_change_when_the_data_does_not` |
| GTF-11 | Un servicio puede terminar después de medianoche. | `test_gtfs_time_allows_more_than_24_hours` |
| GTF-12 | De cada parada se sabe cuántos metros lleva recorridos el bus. | `test_project_onto_the_line` |

## Revisión

| Código | Requisito | Prueba |
|---|---|---|
| RGT-01 | El archivo que arma Morlaco no tiene problemas. | `test_the_feed_morlaco_builds_has_no_problems` |
| RGT-02 | Se avisa si el ZIP no se puede leer o le faltan archivos. | `test_unreadable_or_incomplete_zip` |
| RGT-03 | Se avisa si algo apunta a un dato que no existe. | `test_broken_references` |
| RGT-04 | Se avisa si una parada cae fuera de Cuenca o una frecuencia es imposible. | `test_stop_outside_cuenca_and_impossible_frequency` |
| RGT-05 | Se avisa si la hora o la distancia retrocede entre paradas. | `test_times_that_go_back` |
| RGT-06 | Se avisa 60 días antes de que venza el calendario. | `test_warns_before_the_calendar_expires` |
| RGT-07 | Si el validador oficial no encuentra nada, no se avisa nada. | `test_validator_without_notices_asks_for_nothing` |
| RGT-08 | Del validador oficial se listan primero los errores; lo informativo se omite. | `test_validator_lists_errors_first_and_skips_informative_notices` |
| RGT-09 | Se avisa si el validador oficial no se ejecutó o falló por dentro. | `test_validator_that_did_not_run_or_failed_internally` |
