# Calles

Publica las calles, los barrios, los centros de salud y las farmacias de Cuenca que tiene OpenStreetMap, para buscar
una dirección sin depender de otro servicio.

## Calles y lugares

| Código | Requisito | Prueba |
|---|---|---|
| STR-01 | El trazado se simplifica con 4 m de tolerancia: se quitan los puntos casi alineados y se conservan las esquinas. | `test_simplify_removes_nearly_aligned_points` |
| STR-02 | Cada calle sale una vez, con todos sus tramos, sus otros nombres y su tipo más importante; las gradas y los senderos no salen. | `test_parse_overpass_groups_by_name_and_filters` |
| STR-03 | Con una sola consulta se escriben calles, barrios, salud y farmacias. | `test_fetch_queries_overpass_inside_cuenca` |
| STR-04 | Cada barrio o urbanización es un punto dentro de la ciudad; si dos se llaman igual, queda el más importante. | `test_parse_neighborhoods_takes_places_parishes_and_developments` |
| STR-05 | Los hospitales con emergencias, los centros de salud y los demás hospitales se distinguen; lo que no es atención general no sale. | `test_parse_health_classifies_and_drops_what_is_not_general_care` |
| STR-07 | Un hospital o centro de salud anotado dos veces casi en el mismo sitio («Hospital del Río» y «Hospital Universitario del Río») sale una sola vez. | `test_parse_health_does_not_repeat_a_hospital_with_two_names` |
| STR-08 | Un barrio cuyo nombre no nombra nada («condominio», «departamentos») no sale. | `test_parse_neighborhoods_leaves_out_names_that_name_nothing` |
| STR-09 | Salen como `parroquia` las 36 del cantón y ninguna más, también las que quedan lejos de la ciudad. Su punto es el centro poblado que tiene OpenStreetMap (el pueblo, la plaza, la iglesia o un servicio público), nunca el centro geométrico, y cae dentro de su contorno. | `test_parishes_are_the_36_of_the_canton_at_their_town_center`, `test_the_published_parishes_are_inside_their_outline` |
| STR-10 | Una comunidad que OpenStreetMap dibuja como área sale como `hamlet`, no como parroquia. | `test_a_community_is_not_a_parish` |
| STR-11 | Si OpenStreetMap ya no tiene el centro de una parroquia, lo demás se publica y el resumen dice cuál falta. | `test_a_parish_without_its_center_is_reported` |
| STR-12 | Los nombres con un error evidente se corrigen al bajar, con una lista corta hecha a mano (también los de calles, paradas, direcciones y otros datos de la ciudad); los demás no se tocan. Una calle escrita de dos formas sale una sola vez: la avenida es «Ordóñez Lasso», como la escriben el Municipio y la prensa, no «Lazo». | `test_typos.py::test_known_mistakes_are_corrected`, `test_typos.py::test_a_street_written_two_ways_comes_out_as_one`, `test_typos.py::test_the_rest_is_left_alone`, `test_typos.py::test_no_published_name_has_a_known_mistake` |
| STR-13 | Una calle cuyo «nombre» es una nota y no un nombre («Entrada privada», «Calle sin nombre») no sale: nadie la busca así y tapa a las calles de verdad en el buscador. | `test_a_street_named_with_a_note_is_left_out` |
| STR-06 | Salen todas las farmacias de la ciudad, sin repetir la misma. | `test_parse_pharmacies_takes_all_without_repeating_any` |

## Consultas a OpenStreetMap (Overpass)

| Código | Requisito | Prueba |
|---|---|---|
| OSM-01 | Si el servidor principal responde, no se usa ningún otro. | `test_mirrors_are_not_tried_when_the_main_server_answers` |
| OSM-02 | Si no responde, se prueba con el siguiente. | `test_the_next_server_is_used_when_the_main_one_does_not_answer` |
| OSM-03 | Si avisa de demasiadas consultas, se prueba con el siguiente. | `test_too_many_requests_also_moves_on_to_the_next_server` |
| OSM-04 | Una respuesta incompleta no se acepta. | `test_a_response_cut_short_by_a_timeout_is_rejected` |
| OSM-07 | Si un servidor manda una página de error en vez de los datos, aunque la dé por buena, se prueba con el siguiente; si ninguno responde, el error dice qué servidor fue. | `test_an_error_page_sent_as_a_good_answer_moves_on_to_the_next_server`, `test_an_error_page_from_every_server_names_the_server` |
| OSM-05 | Si ninguno responde, el error es el del principal y dice también qué respondió cada uno de los otros. | `test_the_main_server_error_is_raised_when_none_answers`, `test_a_mirror_http_error_also_shows_in_the_message` |
| OSM-06 | Un error en la consulta misma se informa enseguida, sin probar otros servidores. | `test_a_query_error_is_not_hidden_by_another_server` |
| OSM-142 | Un teléfono de hospital con cifras de más o de menos no se publica. | `test_streets.py::test_a_hospital_phone_that_cannot_be_dialled_is_dropped` |
| OSM-140 | El teléfono de un hospital puesto a mano gana al de OpenStreetMap. | `test_hospital_phones.py::test_the_phone_kept_by_hand_wins` |
