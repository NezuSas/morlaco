# Buses

Publicar las líneas de bus de Cuenca: rutas, horarios, recorridos, paradas y trazados de las urbanas, las líneas a las
parroquias y la hora del último bus.

Código: `sources/buses.py` (`BusesSource`), `sources/rural_buses.py` (`RuralBusesSource`) y `sources/duties.py`
(`BusDutiesSource`). Pruebas: `tests/test_buses.py`, `tests/test_rural_buses.py` y `tests/test_duties.py`.

## Líneas urbanas

| Código | Requisito | Prueba |
|---|---|---|
| BUS-01 | Las rutas salen del portal del Municipio, ordenadas por línea y sentido, con inicio, fin e intervalo en minutos. | `test_parse_routes_sorts_by_line_number_and_direction`, `test_interval_minutes` |
| BUS-02 | Si una línea no trabaja un tipo de día, ese horario queda vacío. | `test_parse_routes_without_weekend_service` |
| BUS-03 | El recorrido conserva el orden y los nombres del Municipio, y los trae además pulidos para mostrarlos. | `test_parse_paths_groups_and_keeps_the_order` |
| BUS-04 | Las coordenadas con puntos de miles se corrigen; una vacía es un error. | `test_fix_coordinate`, `test_fix_coordinate_fails_if_empty` |
| BUS-05 | Las paradas con coordenadas rotas o fuera de Cuenca se descartan y se cuentan. | `test_parse_stops_discards_broken_and_outside_cuenca` |
| BUS-06 | De cada conjunto del portal se usa el CSV más reciente. | `test_latest_csv` |
| BUS-07 | Se publican rutas, recorridos, paradas, trazados y el archivo GTFS, con la licencia de la fuente. | `test_fetch_queries_the_ckan_api` |
| BUS-08 | Se suman las paradas de la IDE que no están a menos de 30 m de una del portal. | `test_adds_the_ide_stops_missing_from_the_portal` |
| BUS-09 | Si la IDE no responde, quedan los trazados y las paradas ya publicados, y los datos lo dicen. | `test_uses_the_published_shapes_if_the_ide_does_not_respond`, `test_keeps_the_published_ide_stops_if_the_ide_does_not_respond` |
| BUS-10 | Si la IDE no responde y tampoco hay trazados publicados, la fuente falla con el error de la IDE. | `test_fails_with_the_ide_error_if_there_are_no_published_shapes` |
| BUS-11 | Si la IDE responde mal, la fuente falla: no se tapa con lo publicado. | `test_an_ide_data_error_is_not_covered_up_with_the_published_shapes`, `test_ide_stops_with_broken_data_fail` |
| BUS-12 | De cada trazado que falta se dice qué fuente haría falta. | `test_missing_shapes_say_which_source_is_missing` |
| BUS-140 | Si tres o más paradas se llaman igual, su nombre dice además la calle o el barrio que tienen al lado. | `test_stop_names.py::test_stops_with_the_same_name_say_what_is_next_to_them` |
| BUS-143 | Entre lo que tiene cerca, cada una de esas paradas toma lo que menos comparte con las otras del mismo nombre; un lugar que el nombre ya dice, aunque escrito un poco distinto («Huizhil» y «Huishil»), no cuenta. | `test_stop_names.py::test_repeated_stops_take_what_tells_them_apart` |
| BUS-141 | Una parada a más de 40 m de toda línea publicada lleva `sin_linea_cerca`. | `test_stop_names.py::test_a_stop_far_from_every_line_is_marked` |
| BUS-142 | Una parada repetida con el mismo nombre a menos de 5 m de otra se publica una sola vez. | `test_a_stop_listed_several_times_in_one_place_is_merged` |

## Líneas a las parroquias

| Código | Requisito | Prueba |
|---|---|---|
| RUR-01 | De la página del Consorcio SIR se leen las líneas, su empresa y sus PDF. | `test_parse_page_reads_companies_lines_and_pdfs` |
| RUR-02 | Son parroquiales las líneas sin número; de las urbanas ni se bajan los PDF. | `test_rural_lines_are_the_ones_without_a_number`, `test_fetch_only_rural_lines_and_no_pdf_of_another_line` |
| RUR-03 | Las paradas de ida y de regreso se leen en orden, vengan en lista o en tabla con códigos. | `test_bulleted_stops_in_two_columns`, `test_stops_in_a_table_with_codes`, `test_stops_with_an_empty_return_column` |
| RUR-04 | El recorrido y el horario se publican solo si el PDF los dice con claridad. | `test_route_with_path_and_timetable`, `test_route_discards_pages_of_another_line_and_unreadable_ones` |
| RUR-05 | Las páginas de otra línea no se usan, pero una errata en el título no impide reconocer la línea. | `test_route_discards_pages_of_another_line_and_unreadable_ones`, `test_recognizes_the_title_even_if_it_differs` |
| RUR-06 | Un PDF de paradas de una línea urbana, o enlazado en varias líneas, se descarta y se dice por qué. | `test_fetch_only_rural_lines_and_no_pdf_of_another_line` |
| RUR-07 | Un PDF que ya no existe se anota y se sigue; si el servidor falla, la fuente falla. | `test_fetch_skips_a_pdf_that_no_longer_exists`, `test_fetch_does_not_hide_server_errors` |
| RUR-08 | Si la página cambia y no trae líneas, la fuente falla. | `test_fetch_fails_if_the_page_changes_and_has_no_lines` |

## Primer y último bus

| Código | Requisito | Prueba |
|---|---|---|
| DUT-01 | La tabla se encuentra por el botón «HORARIOS» de la página de noticias. | `test_finds_the_horarios_button` |
| DUT-02 | De cada línea se leen el primer y el último turno, con su punta y su hora. | `test_reads_each_line_with_its_first_and_last_shift` |
| DUT-03 | Una punta se reconoce aunque venga abreviada o mal escrita. | `test_same_place_even_if_abbreviated_or_misspelled` |
| DUT-04 | Cada línea se empareja con la del Municipio por número, por nombre o por sus puntas. Si hay duda, no se empareja. | `test_matches_by_number_by_terminals_and_by_name` |
| DUT-05 | El último bus de un sentido es el que sale de su punta; si no se reconoce, la hora más tarde, marcada como no exacta. | `test_the_last_bus_is_the_one_from_each_direction_terminal` |
| DUT-06 | Se publican la tabla y el último bus de cada sentido reconocido. | `test_fetch_stores_the_table_and_the_last_bus_of_each_direction` |
| DUT-07 | Si falta el botón o la tabla viene vacía, la fuente falla. | `test_fails_loudly_without_button_or_lines` |
| DUT-08 | Si la punta de salida tiene otro nombre, el sentido se reconoce por adónde va el bus, por las primeras y últimas paradas del recorrido o porque el otro sentido ya se sabe. Si dos salidas calzan, no se adivina. | `test_the_direction_is_known_by_where_the_bus_is_headed`, `test_the_direction_is_known_by_the_ends_of_the_published_path`, `test_a_terminal_with_another_name_in_the_table` |
