# Agua y avisos de prensa

Encontrar en El Mercurio los avisos que nadie publica como datos abiertos: cortes de agua, cierres de vías, cortes de luz
y días de descanso por decreto. Son avisos sin revisar: siempre llevan el enlace a la nota.

Código: `sources/el_mercurio.py`, `sources/water.py` (`WaterNoticesSource`), `sources/press.py` (`PressNoticesReader`) y
`sources/holidays.py` (`HolidayNoticesSource`). Pruebas: `tests/test_water.py`, `tests/test_press.py` y
`tests/test_holidays.py`.

## Cortes de agua

| Código | Requisito | Prueba |
|---|---|---|
| WAT-01 | Una nota es un aviso si su título habla de un corte de agua y la nota es de Cuenca o de ETAPA; las de otros cantones no cuentan. | `test_recognizes_water_cut_notices_by_headline` |
| WAT-02 | Los avisos salen del más nuevo al más viejo y dicen si citan a ETAPA. | `test_parse_notes_keeps_only_notices_newest_first` |
| WAT-03 | Se hacen varias búsquedas de las tres últimas semanas y cada nota sale una sola vez. | `test_fetch_merges_the_searches_without_repeats` |
| WAT-04 | De la nota se leen el día y el horario. Lo que no se puede leer queda vacío: no se adivina. | `test_read_schedule_reads_the_day_and_hours_of_the_article` |
| WAT-05 | Una fecha pasada o a más de dos semanas de la nota no se toma como la del corte. | `test_read_schedule_reads_the_day_and_hours_of_the_article` |
| WAT-06 | Un aviso está pendiente hasta que una persona lo copia como corte o lo descarta. | `test_pending_leaves_out_confirmed_and_discarded` |
| WAT-07 | «Por confirmar» solo se muestran los pendientes que citan a ETAPA y no han pasado (si duran varios días, hasta el último); sin fecha, duran dos días. | `test_unconfirmed_keeps_only_pending_current_etapa_notices`, `test_unconfirmed_keeps_a_notice_until_its_last_day` |
| WAT-08 | Si la nota anuncia varios días («sábado 5 y domingo 6»), `fecha` es el primero y se añade `fecha_fin`, el último; con un solo día no hay `fecha_fin`. Vale también para los cierres y la luz. | `test_read_schedule_reads_every_day_of_a_notice_of_several_days` |
| WAT-09 | Si la nota da varios horarios distintos, `desde` y `hasta` quedan vacíos: con el primero, el aviso se quitaría antes de tiempo. | `test_read_schedule_reads_every_day_of_a_notice_of_several_days` |
| WAT-140 | Un corte anunciado con otras palabras («no tendrán agua potable», «se quedaron sin agua», «racionar») también se reconoce. | `test_real_headlines_that_were_lost_are_notices` |
| WAT-141 | Un título que podría ser un corte pero no lo dice claro sale aparte, en `dudosos`, para que una persona lo lea: no se muestra ni se pierde. | `test_a_headline_that_is_not_clear_is_left_for_a_person` |

## Cierres de vías y cortes de luz en la prensa

| Código | Requisito | Prueba |
|---|---|---|
| PRE-01 | Un título que anuncia un cierre de vías o un desvío en Cuenca es un aviso; los de otras ciudades, no. | `test_recognizes_road_closures_by_headline` |
| PRE-02 | Un título que anuncia cortes de luz que tocan a Cuenca o al Azuay es un aviso; si los desmiente, no. | `test_recognizes_power_cuts_by_headline` |
| PRE-03 | Cada tema va a su archivo, sin notas repetidas, y dice si cita a la EMOV o a la Centro Sur. | `test_read_stores_closures_and_power_cuts_without_repeats` |
| PRE-04 | Si un tema falla, el otro y el agua se publican igual. | `test_a_failing_topic_stops_neither_the_other_nor_the_water` |
| PRE-140 | Las restricciones y los cierres de accesos, calles o carriles también son cierres de vías. | `test_real_headlines_that_were_lost_are_closures` |
| PRE-141 | Una obra que cerrará una vía y no lo dice en el título sale en `dudosos`. | `test_a_headline_that_does_not_say_it_is_doubtful` |
| PRE-142 | De los reportes de vías de hoy y de ayer se publican, en `movilidad/carreteras.json`, las carreteras cerradas o con paso parcial, con su fecha y su enlace. | `test_roads.py::test_only_the_highways_that_are_not_open_are_published` |
| PRE-143 | La carretera que se aconseja para rodear un cierre no sale como cerrada. | `test_roads.py::test_the_way_around_is_not_taken_for_the_closed_one` |

## Días de descanso por decreto

| Código | Requisito | Prueba |
|---|---|---|
| HOL-01 | Es un aviso el título que anuncia un día de descanso, un feriado decretado o un traslado; no los de turismo o servicios. | `test_recognizes_day_off_notices_by_headline`, `test_parse_notes_keeps_the_notices` |
| HOL-02 | Está pendiente lo publicado desde la última revisión que no es fuente de ningún día ni está descartado. | `test_pending_neither_reviewed_nor_discarded` |
| HOL-03 | Se buscan los últimos 30 días y cada nota sale una sola vez. | `test_fetch_merges_the_searches_without_repeats` |
