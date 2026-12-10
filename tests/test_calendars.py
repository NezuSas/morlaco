from morlaco import calendars

ZONE_4 = {
    "zona": 4,
    "nombre": "Zona 4",
    "dias": ["lunes", "miércoles", "viernes"],
    "dias_iso": [1, 3, 5],
    "desde": "20:00",
    "hasta": "24:00",
    "dia_reciclaje": "miércoles",
}


def unfold(ics: str) -> list[str]:
    """Undo the line folding of iCalendar."""
    return ics.replace("\r\n ", "").split("\r\n")


def events(ics: str) -> list[dict[str, str]]:
    found, current = [], None
    for line in unfold(ics):
        if line == "BEGIN:VEVENT":
            current = {}
        elif line == "END:VEVENT":
            found.append(current)
            current = None
        elif current is not None and ":" in line and "VALARM" not in line:
            key, value = line.split(":", 1)
            current.setdefault(key, value)
    return found


def test_structure_and_crlf_line_breaks():
    ics = calendars.zone_calendar(ZONE_4)
    assert ics.startswith("BEGIN:VCALENDAR\r\nVERSION:2.0\r\n")
    assert ics.endswith("END:VCALENDAR\r\n")
    assert "\n" not in ics.replace("\r\n", "")
    assert "X-WR-CALNAME:♻️ Cuenca limpia (zona 4)" in unfold(ics)
    assert "X-APPLE-CALENDAR-COLOR:#2D63A8" in ics
    assert "TZID:America/Guayaquil" in ics


def test_two_events_black_bag_and_recycling_day():
    black, light_blue = events(calendars.zone_calendar(ZONE_4))
    assert black["RRULE"] == "FREQ=WEEKLY;BYDAY=MO,FR"
    assert black["SUMMARY"] == "🗑️ Recolección: bolsa negra"
    assert light_blue["RRULE"] == "FREQ=WEEKLY;BYDAY=WE"
    assert light_blue["SUMMARY"] == "♻️ Recolección: bolsa negra y celeste"
    assert black["UID"] != light_blue["UID"]


def test_a_schedule_until_24_ends_at_midnight_of_the_next_day():
    black, light_blue = events(calendars.zone_calendar(ZONE_4))
    # January 5, 2026 is a Monday; Wednesday is the 7th.
    assert black["DTSTART;TZID=America/Guayaquil"] == "20260105T200000"
    assert black["DTEND;TZID=America/Guayaquil"] == "20260106T000000"
    assert light_blue["DTSTART;TZID=America/Guayaquil"] == "20260107T200000"


def test_zone_on_tuesday_thursday_saturday_mornings():
    zone = {
        **ZONE_4,
        "zona": 5,
        "dias": ["martes", "jueves", "sábado"],
        "dias_iso": [2, 4, 6],
        "desde": "08:00",
        "hasta": "12:00",
        "dia_reciclaje": "jueves",
    }
    black, light_blue = events(calendars.zone_calendar(zone))
    assert black["RRULE"] == "FREQ=WEEKLY;BYDAY=TU,SA"
    assert black["DTSTART;TZID=America/Guayaquil"] == "20260106T080000"
    assert black["DTEND;TZID=America/Guayaquil"] == "20260106T120000"
    assert light_blue["DTSTART;TZID=America/Guayaquil"] == "20260108T080000"


def test_without_a_recycling_day_there_is_one_event():
    (event,) = events(calendars.zone_calendar({**ZONE_4, "dia_reciclaje": None}))
    assert event["RRULE"] == "FREQ=WEEKLY;BYDAY=MO,WE,FR"


def test_reminder_one_hour_before():
    ics = calendars.zone_calendar(ZONE_4)
    assert ics.count("BEGIN:VALARM") == 2
    assert "TRIGGER:-PT60M" in ics


def test_does_not_depend_on_the_date_it_is_generated_on():
    assert calendars.zone_calendar(ZONE_4) == calendars.zone_calendar(dict(ZONE_4))
    assert "DTSTAMP:20260101T000000Z" in calendars.zone_calendar(ZONE_4)


def test_escape():
    assert calendars.escape("a, b; c\\d\ne") == "a\\, b\\; c\\\\d\\ne"


def test_folds_long_lines_without_breaking_accents():
    line = "DESCRIPTION:" + "Recolección de basura en tu zona. " * 6
    chunks = calendars.fold(line)
    assert len(chunks) > 1
    assert all(len(t.encode("utf-8")) <= 75 for t in chunks)
    assert all(t.startswith(" ") for t in chunks[1:])
    assert "".join(t[1:] if i else t for i, t in enumerate(chunks)) == line


def test_every_line_of_the_file_fits_in_75_bytes():
    ics = calendars.zone_calendar(ZONE_4)
    assert all(len(line.encode("utf-8")) <= 75 for line in ics.split("\r\n"))


def test_the_description_says_what_to_take_out_and_when():
    black, light_blue = events(calendars.zone_calendar(ZONE_4))
    black_text = black["DESCRIPTION"].replace("\\n", "\n").replace("\\,", ",")
    assert "entre las 20:00 y la medianoche" in black_text
    assert "Saque la bolsa negra antes de las 20:00" in black_text
    assert "La bolsa celeste (reciclables) va el miércoles" in black_text
    assert "Patrimonio Cultural de la Humanidad" in black_text
    assert "bolsa celeste (reciclables) antes de las 20:00" in light_blue["DESCRIPTION"]
    assert black["LOCATION"] == "Zona 4 de recolección\\, Cuenca\\, Ecuador"


WATER = {
    "cortes": [
        {
            "fecha": "2026-11-20",
            "desde": "09:00",
            "hasta": "18:00",
            "es": {"sectores": "Totoracocha, Las Retamas", "motivo": "Una tubería nueva"},
            "fuente": {"nombre": "El Mercurio", "url": "https://ejemplo.ec/nota"},
        },
        {"fecha": "2026-11-05", "es": {"sectores": "Baños"}},
    ]
}


def test_water_calendar_has_one_event_per_cut():
    ics = calendars.water_calendar(WATER)
    assert ics.startswith("BEGIN:VCALENDAR\r\n") and ics.endswith("END:VCALENDAR\r\n")
    assert all(len(line.encode()) <= 75 for line in ics.split("\r\n"))
    first, second = events(ics)
    # In date order. With no published hours, the cut takes the whole day.
    assert first["DTSTART;VALUE=DATE"] == "20261105"
    assert first["DTEND;VALUE=DATE"] == "20261106"
    assert "\\n\\n\\n" not in first["DESCRIPTION"]  # no extra blank lines
    assert second["DTSTART;TZID=America/Guayaquil"] == "20261120T090000"
    assert second["DTEND;TZID=America/Guayaquil"] == "20261120T180000"
    assert second["UID"] == "morlaco-agua-2026-11-20-0900@nezusas.github.io"
    assert "Totoracocha" in second["DESCRIPTION"] and "Una tubería nueva" in second["DESCRIPTION"]
    assert "TRIGGER:-PT12H" in ics  # the reminder, the evening before


def test_water_calendar_without_cuts_is_valid():
    ics = calendars.water_calendar({"cortes": []})
    assert "BEGIN:VEVENT" not in ics
    assert ics.endswith("END:VCALENDAR\r\n")


def test_water_calendar_does_not_repeat_identifiers():
    outage = {"fecha": "2026-11-20", "desde": "09:00", "hasta": "12:00", "es": {"sectores": "A"}}
    ics = calendars.water_calendar({"cortes": [outage, {**outage, "es": {"sectores": "B"}}]})
    uids = [line for line in ics.split("\r\n") if line.startswith("UID:")]
    assert len(uids) == len(set(uids)) == 2


def test_holiday_calendar_has_an_all_day_event_per_date():
    holidays = {
        "dias": [
            {
                "fecha": "2027-01-01",
                "es": "año Nuevo",
                "fuente": {"nombre": "Decreto", "url": "https://x.ec"},
            },
            {"fecha": "2026-12-25", "es": "Navidad"},
        ]
    }
    ics = calendars.holiday_calendar(holidays)
    christmas, new_year = events(ics)
    assert (
        christmas["DTSTART;VALUE=DATE"] == "20261225"
        and christmas["DTEND;VALUE=DATE"] == "20261226"
    )
    assert christmas["UID"] == "morlaco-feriado-2026-12-25@nezusas.github.io"
    assert new_year["SUMMARY"].endswith("Año Nuevo")  # with a capital letter
    assert "Decreto" in new_year["DESCRIPTION"]
    assert all(len(line.encode()) <= 75 for line in ics.split("\r\n"))
