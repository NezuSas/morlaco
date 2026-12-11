# Trazados

Publica por dónde pasan las líneas de bus y el tranvía.

## Líneas de bus

| Código | Requisito | Prueba |
|---|---|---|
| TRA-01 | Se usa el archivo de trazados más reciente del portal; si no hay, es un error. | `test_latest_zip_picks_the_newest_one_with_geometry` |
| TRA-02 | De cada trazado se sabe la línea, el tipo, el destino y el sentido; un nombre desconocido es un error. | `test_describe_reads_line_kind_destination_and_direction`, `test_describe_fails_with_an_unknown_name` |
| TRA-03 | Los trazados se publican en longitud y latitud, simplificados y ordenados por línea. | `test_parse_shapefile_converts_and_sorts` |
| TRA-04 | Un archivo con otro sistema de coordenadas no se acepta. | `test_parse_shapefile_requires_utm_17_south` |
| TRA-05 | La conversión de coordenadas coincide con la de referencia (pyproj). | `test_utm_to_geographic_matches_pyproj` |
| TRA-06 | Un trazado más nuevo de la IDE reemplaza la ida y el retorno de su línea, nunca uno solo; los alargues se quedan. | `test_parse_ide_and_replace_the_line` |
| TRA-07 | Un alargue separado de su línea se une por las calles, sin cambiar de calle si no hace falta. | `test_join_extensions_stays_on_the_same_street` |
| TRA-08 | Un alargue ya unido no se toca, y uno demasiado lejos (más de 3 km) no se une. | `test_join_extensions_leaves_joined_ones_and_invents_no_long_stretch` |
| TRA-09 | Los trazados que la fuente publica con el nombre de otro sentido o dibujados al revés (16, 22, 11B, 31 y 33) se corrigen, y los datos dicen cuáles; si la fuente se arregla, la corrección deja de aplicarse. | `test_correct_shapes_fixes_the_known_mistakes`, `test_a_correction_stops_applying_when_the_source_is_fixed` |

## Tranvía

| Código | Requisito | Prueba |
|---|---|---|
| TRV-01 | Cada estación sale una vez por lugar, con los sentidos que paran allí y su orden; el patio taller no sale. | `test_parse_stations_merges_both_directions` |
| TRV-02 | Una respuesta rara o con muy pocas estaciones no se acepta. | `test_parse_stations_rejects_odd_responses` |
| TRV-03 | El recorrido sigue los rieles, por la vía de cada sentido. | `test_path_follows_the_rails_on_each_direction_track` |
| TRV-04 | Si una estación no tiene rieles cerca, no se inventa el recorrido. | `test_path_fails_when_a_station_has_no_rail_nearby` |
| TRV-05 | Si fallan los rieles, las estaciones se publican igual. | `test_fetch_publishes_the_stations_even_without_rails` |
