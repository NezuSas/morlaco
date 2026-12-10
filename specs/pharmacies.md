# Farmacias de turno

Publicar las farmacias de turno de Cuenca por semana, según los PDF mensuales de ARCSA.

Código: `sources/pharmacies.py` (`DutyPharmaciesSource`). Pruebas: `tests/test_pharmacies.py`.

| Código | Requisito | Prueba |
|---|---|---|
| PHA-01 | De la página de ARCSA se toman solo los PDF del Azuay, del más antiguo al más nuevo. | `test_list_pdfs_only_azuay_sorted` |
| PHA-02 | Un año mal escrito se corrige con el del PDF, también en la semana que pasa de diciembre a enero. | `test_fix_week` |
| PHA-03 | Dos fechas que no forman una semana de turno no se usan. | `test_fix_week` |
| PHA-04 | El teléfono sale listo para llamar o, si no sirve, vacío. | `test_dialable_phone` |
| PHA-05 | La dirección se lee como la escribe la gente: «Vega Muñoz 6-72 y Borrero». | `test_readable_address` |
| PHA-06 | El nombre sale sin códigos de sucursal ni erratas conocidas. | `test_pharmacy_name` |
| PHA-07 | Una farmacia partida en varias filas se une, y hereda la semana si su celda está combinada. | `test_table_reader_joins_rows_and_inherits_dates` |
| PHA-08 | Solo salen las de Cuenca; las que dicen Cuenca pero nombran otro cantón en la dirección se descartan y se cuentan. | `test_group_cuenca_discards_other_cantons` |
