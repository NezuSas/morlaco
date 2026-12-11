# Parroquias

Publica el contorno de las parroquias de Cuenca que tiene OpenStreetMap, para saber a cuál pertenece una casa.

| Código | Requisito | Prueba |
|---|---|---|
| PAR-01 | Salen las 15 parroquias urbanas y las 21 rurales, cada una con su nombre, su tipo (`urbana` o `rural`) y su contorno cerrado. | `test_every_parish_comes_out_with_its_closed_outline` |
| PAR-02 | Se piden solo las parroquias de Cuenca: ni las de cantones vecinos ni las comunidades. | `test_fetch_asks_only_for_the_parishes_of_cuenca` |
| PAR-03 | Una parroquia en dos pedazos sale con los dos. | `test_a_parish_in_two_parts_keeps_both` |
| PAR-04 | Si falta una parroquia, cambió de nombre o su contorno no se cierra, no se publica nada y queda lo anterior. | `test_nothing_is_published_when_an_outline_is_missing_or_broken` |
| PAR-05 | El archivo publicado pesa menos de 250 KB y cada punto de la ciudad cae en una sola parroquia, sin huecos ni cruces. | `test_the_published_outlines_cover_the_city_without_overlapping` |
| PAR-07 | Hermano Miguel y Machángara, que no tienen nombre en OpenStreetMap, son las que dice la prensa: Las Orquídeas y la av. del Toril están en Hermano Miguel; Los Ángeles y la av. de los Migrantes, en Machángara. | `test_the_two_unnamed_outlines_match_what_the_press_says` |
| PAR-06 | Un lugar conocido cae en su parroquia. | `test_the_published_outlines_tell_the_parish_of_a_place` |
