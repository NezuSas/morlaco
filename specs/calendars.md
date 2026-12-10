# Calendarios

Archivos `.ics` para suscribirse desde Google Calendar, el iPhone u Outlook: la basura de cada zona, los cortes de agua y los feriados.

| Código | Requisito | Prueba |
|---|---|---|
| CAL-01 | Los archivos son iCalendar válidos: saltos de línea CRLF, líneas de 75 bytes como mucho y textos escapados | `test_calendars.py::test_structure_and_crlf_line_breaks`, `test_every_line_of_the_file_fits_in_75_bytes`, `test_folds_long_lines_without_breaking_accents`, `test_escape` |
| CAL-02 | El archivo de una zona solo cambia si cambia su horario, no con la fecha en que se genera | `test_calendars.py::test_does_not_depend_on_the_date_it_is_generated_on` |
| CAL-03 | Cada zona tiene dos eventos semanales: los días de bolsa negra y el día de reciclaje. Sin día de reciclaje, uno solo | `test_calendars.py::test_two_events_black_bag_and_recycling_day`, `test_without_a_recycling_day_there_is_one_event`, `test_zone_on_tuesday_thursday_saturday_mornings` |
| CAL-04 | Un horario hasta las 24:00 termina a la medianoche del día siguiente | `test_calendars.py::test_a_schedule_until_24_ends_at_midnight_of_the_next_day` |
| CAL-05 | El aviso de la basura llega una hora antes y el evento dice qué bolsa sacar y cuándo | `test_calendars.py::test_reminder_one_hour_before`, `test_the_description_says_what_to_take_out_and_when` |
| CAL-06 | Cada corte de agua confirmado es un evento, con aviso 12 horas antes; sin horario publicado, ocupa el día entero | `test_calendars.py::test_water_calendar_has_one_event_per_cut` |
| CAL-07 | Sin cortes, el calendario de agua está vacío pero es válido | `test_calendars.py::test_water_calendar_without_cuts_is_valid` |
| CAL-08 | Dos cortes el mismo día y a la misma hora no comparten identificador | `test_calendars.py::test_water_calendar_does_not_repeat_identifiers` |
| CAL-09 | Cada feriado es un evento de día entero, con su fuente | `test_calendars.py::test_holiday_calendar_has_an_all_day_event_per_date` |
