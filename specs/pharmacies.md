# Farmacias de turno

Publicar las farmacias de turno de Cuenca por semana, según los PDF mensuales de ARCSA.

Código: `sources/pharmacies.py` (`DutyPharmaciesSource`). Pruebas: `tests/test_pharmacies.py`.

| Código | Requisito | Prueba |
|---|---|---|
| PHA-01 | De la página de ARCSA se toman solo los PDF del Azuay, del más antiguo al más nuevo. | `test_list_pdfs_only_azuay_sorted` |
| PHA-02 | Un año mal escrito se corrige con el del PDF, también en la semana que pasa de diciembre a enero. | `test_fix_week` |
| PHA-03 | Dos fechas que no forman una semana de turno no se usan. | `test_fix_week` |
| PHA-04 | El teléfono sale listo para llamar o, si no sirve, vacío (relleno, o le faltan cifras). | `test_dialable_phone` |
| PHA-05 | La dirección se lee como la escribe la gente: «Vega Muñoz 6-72 y Borrero». Si ARCSA no dice la otra calle, queda la primera sola, sin palabras sueltas ni inventar nada. | `test_readable_address` |
| PHA-06 | El nombre sale sin códigos de sucursal ni erratas conocidas. | `test_pharmacy_name` |
| PHA-07 | Una farmacia partida en varias filas se une, y hereda la semana si su celda está combinada. | `test_table_reader_joins_rows_and_inherits_dates` |
| PHA-08 | Solo salen las de Cuenca; las que dicen Cuenca pero nombran otro cantón en la dirección se descartan y se cuentan. | `test_group_cuenca_discards_other_cantons` |
| PHA-09 | El final de una dirección que cae solo en su fila («Av. / Girón») no se toma por otra farmacia ni borra la semana de las que siguen. | `test_table_reader_does_not_take_the_end_of_an_address_for_a_city` |
| PHA-10 | Si la tabla escribe un mismo número con prefijo en una farmacia y sin él en otra («022993100» y «2993100»), en las dos sale con el prefijo. | `test_group_cuenca_completes_a_phone_the_table_writes_with_prefix` |
| PHA-140 | La farmacia de turno lleva su lugar (`lat`, `lon`) si su esquina, aun con una errata, está en el mapa. | `test_pharmacy_places.py::test_a_pharmacy_is_placed_at_its_corner_even_with_a_typo` |
| PHA-142 | Una calle escrita de otro modo es la misma: «Diez» y «10», «Pte.» y «Presidente», «Vásquez» y «V.», «Johan» y «Jhoan»; y el número suelto entre dos calles las separa. Una inicial sola no basta. | `test_pharmacy_places.py::test_a_street_written_another_way_is_the_same` |
| PHA-141 | Si no hay seguridad de dónde queda, sale sin lugar: no se adivina. | `test_pharmacy_places.py::test_one_without_a_corner_is_placed_only_if_there_is_no_doubt` |
| PHA-143 | Una sucursal de cadena («Medicity Luis de León») sin esquina en el mapa toma el lugar de la única farmacia de esa marca («Medicity») en una calle de su dirección. | `test_pharmacy_places.py::test_a_branch_takes_the_place_of_the_only_shop_of_its_brand_on_its_street` |
