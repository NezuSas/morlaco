/** The schedule of a garbage zone in sentences: the days of the truck and, if any, the recycling day. */
export function zoneSchedule(translator, zone) {
  const days = translator.text("posterZoneDays", {
    days: translator.list(zone.dias_iso.map((day) => translator.weekday(day))),
    from: zone.desde,
    until: translator.time(zone.hasta),
  });
  if (!zone.dia_reciclaje) return [days];
  const recyclingDay = zone.dias_iso[zone.dias.indexOf(zone.dia_reciclaje)];
  return [days, translator.text("posterZoneRecycling", { day: translator.weekday(recyclingDay) })];
}
