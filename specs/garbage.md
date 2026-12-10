# Recolección de basura

Decir qué días y a qué hora pasa el recolector en cada zona, según el mapa público de EMAC EP.

Código: `sources/emac.py` (`GarbageSource`). Pruebas: `tests/test_emac.py`.

| Código | Requisito | Prueba |
|---|---|---|
| GAR-01 | De «Lunes - Miércoles - Viernes HORARIO: 08h00 a 12h00» salen los días, la hora de inicio y la de fin. | `test_parse_frequency_monday_wednesday_friday` |
| GAR-02 | Los días se reconocen también sin tildes y en minúsculas. | `test_parse_frequency_without_accents_and_thursday_recycling` |
| GAR-03 | El día de la funda celeste es el miércoles o el jueves, según los días de la zona. | `test_parse_frequency_monday_wednesday_friday`, `test_parse_frequency_without_accents_and_thursday_recycling` |
| GAR-04 | Si a una zona le faltan los días o el horario, la fuente falla: no se publica un dato a medias. | `test_parse_frequency_fails_if_incomplete` |
| GAR-05 | Las zonas salen ordenadas por número. Si una no trae nombre o frecuencia, se toman de sus datos extendidos. | `test_parse_kml_reads_sorted_zones_with_their_schedule` |
| GAR-06 | El contorno de cada zona conserva sus huecos y siempre queda cerrado. | `test_parse_kml_geometry_with_hole_and_closed_rings` |
| GAR-07 | Se publican las zonas y un calendario por cada una. | `test_fetch_uses_the_public_kml` |
