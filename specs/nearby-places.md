# Lugares cerca

Muestra los servicios que hay cerca de cada calle: WiFi gratis, mercados, puntos para dejar pilas, Guardia Ciudadana,
bicicletas públicas, ciclovías y puntos de carga eléctrica.

## Servicios del municipio (`ciudad/cerca.geojson`)

| Código | Requisito | Prueba |
|---|---|---|
| CER-01 | Se recuperan las coordenadas mal escritas del portal; lo que no cae en Cuenca se descarta. | `test_geographic_recovers_broken_formats_and_drops_what_is_not_cuenca` |
| CER-02 | Las coordenadas UTM se leen con o sin puntos de miles. | `test_from_utm_with_and_without_thousands_separators` |
| CER-03 | El horario se publica legible, en español y en inglés; si no hay dato, no se publica. | `test_schedule_is_readable_in_both_languages` |
| CER-09 | Las direcciones salen sin las erratas de la fuente («CRNELVARGAS», «S7N»). | `test_an_address_without_the_typos_of_the_source` |
| CER-04 | Una dirección «A y B» se ubica en el cruce de las dos calles, aunque tenga una errata; si no se cruzan, no se ubica. | `test_locate_corner_with_a_typo_and_repeated_words` |
| CER-05 | Un mercado con la longitud rota se ubica por su esquina; si no se puede, se cuenta como descartado. | `test_markets_with_a_broken_longitude_are_located_by_their_corner` |
| CER-06 | Cada destacamento de la Guardia Ciudadana sale una sola vez; si alguna unidad atiende las 24 horas, ese es su horario. | `test_guard_posts_give_one_point_per_post` |
| CER-07 | Las cuatro capas salen en un solo archivo, con la fuente y la fecha de cada una. | `test_fetch_joins_the_four_layers` |
| CER-08 | Ningún punto publicado queda fuera de Cuenca. | `test_published_data_falls_inside_cuenca` |

## Bicicletas y carga eléctrica (`movilidad/`)

| Código | Requisito | Prueba |
|---|---|---|
| MOV-01 | Las estaciones de bicicleta, los puntos de carga y las ciclovías se separan en tres capas; lo que no tiene ubicación se omite. | `test_parse_overpass_splits_the_three_layers` |
| MOV-02 | Con una sola consulta a OpenStreetMap se escriben los tres archivos. | `test_fetch_queries_overpass_and_writes_three_files` |
