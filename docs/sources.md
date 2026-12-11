# Dónde está cada dato de Cuenca

Este documento dice, servicio por servicio, dónde se publica hoy la información, qué tan al día está, si
Morlaco la puede leer sola y qué no tiene fuente. Sirve para mantener Morlaco y para saber dónde buscar cuando
un dato parece viejo.

**Revisado el 10 de noviembre de 2026.** Las fuentes cambian: antes de fiarte de una fila, mira la fecha de
lo último que publicó.

Cómo leer las tablas:

- **Al día**: publicó algo en las últimas semanas y lo publicado sigue vigente.
- **Atrasada**: existe, pero lo último que publicó tiene meses o ya no refleja la realidad.
- **Muerta**: la página existe, pero no publica nada desde hace más de un año.
- **Automática**: Morlaco la lee sola (cada día, cada lunes o en vivo). **A mano**: alguien tiene que leerla y
  copiar el dato.

## Resumen

| Servicio | Mejor fuente hoy | Estado | En Morlaco |
|---|---|---|---|
| Recolección urbana | Mapa de zonas de EMAC EP | Al día | Automática, diaria |
| Recolección rural | Texto general de EMAC EP | Sin detalle | A mano: la regla general |
| Feriados y dónde llevar cada cosa | Páginas de EMAC y ETAPA, y El Mercurio | Al día | A mano |
| Cortes de luz programados | Ninguna web publica los de Cuenca | Sin fuente regular | Automática, avisa del vacío |
| Cortes de agua | El Mercurio | Al día | Detectada a diario y mostrada como "por confirmar"; confirmada a mano |
| Farmacias de turno | PDF mensual de ARCSA | Al día | Automática, diaria |
| Las demás farmacias | OpenStreetMap | Al día según la comunidad; pocas con horario | Automática, cada lunes |
| Buses: horarios y recorridos | Cuenca en Datos (abril de 2026) | Atrasada | Automática, semanal |
| Buses: cambios de 2026 y pasaje | El Mercurio | Al día | A mano |
| Tranvía | API de su web | Al día | Automática, diaria |
| Calidad del aire, UV y temperatura | API de la EMOV | Al día (cada hora) | En vivo |
| WiFi, mercados, pilas, Guardia Ciudadana | Cuenca en Datos (CSV) | WiFi oct-2026; resto 2025 | Automática, semanal |
| Calles, BiciPública, ciclovías | OpenStreetMap | Al día | Automática, semanal |

## Recolección de basura (EMAC EP)

| Fuente | Qué tiene | Estado | Cómo se lee |
|---|---|---|---|
| [Mapa de zonas](https://emac.gob.ec/mapa-zonas-de-recoleccion/) (Google My Maps, KML) | Las 8 zonas urbanas con días y horario | Al día | Automática |
| [Servicio de recolección](https://emac.gob.ec/servicio-de-recoleccion-de-desechos-y-residuos-solidos/) | Funda celeste miércoles o jueves; zona rural: 2 días por semana entre 08:00 y 15:00 | Al día, sin cambios desde mayo de 2024 | A mano |
| [BIOEMAC](https://emac.gob.ec/bioemac/), [escombros](https://emac.gob.ec/gestion-de-escombros/), [obligaciones](https://emac.gob.ec/informacion-obligaciones-y-recomendaciones/) | Dónde llevar orgánicos, vidrio, escombros, agujas | Al día; algunas páginas son de 2024 | A mano |
| El Mercurio, 1 a 3 días antes de cada feriado | Si la recolección cambia (hasta ahora, nunca), qué cierra y qué atiende (salud, escombrera, bancos) | Al día | A mano: va en `servicios` de ese día en `datos/manual/feriados.json`, y la revisión diaria lo recuerda 5 días antes |
| El Mercurio: días de descanso por decreto | Feriados decretados, suspensiones de jornada y traslados (se anuncian con 2 o 3 semanas) | Al día | Semanal, por revisar en `datos/feriados/avisos.json` |
| [Rendición de cuentas 2025](https://emac.gob.ec/wp-content/uploads/2026/05/Rendicion_2025_BC.pdf) | Qué programas siguen activos (Punto Limpio, trueque, funda verde) | Mayo de 2026 | Consulta |
| Línea 139, (07) 4134 801, info@emac.gob.ec | Dudas y denuncias | — | Remitir |

**Sin fuente:** días y horarios de cada parroquia rural (solo hay la regla general); servicio para muebles y
objetos grandes; aceite de cocina, focos y fluorescentes; lista oficial vigente de lo que va en la funda
celeste. Para los horarios rurales habría que pedirlos a EMAC con una solicitud de acceso a la información
pública o a cada junta parroquial.

**Recolección rural, revisado el 2026-11-19.** Lo que publica EMAC en su página de servicio:

- **Área consolidada.** Incluye la zona urbana y las cabeceras parroquiales de Ricaurte, San Joaquín, Sayausí,
  Baños, Turi, El Valle y Santa Ana, que tienen las frecuencias urbanas. Las cabeceras de Ricaurte, San
  Joaquín, Sayausí, Baños, El Valle y Santa Ana caen dentro de las zonas del mapa; la de Turi no.
- **Área rural dispersa.** Las 21 parroquias rurales y sus comunidades tienen recolección con vehículos
  contratados, dos días por semana, entre las 08:00 y las 15:00. EMAC no publica qué días toca en cada
  parroquia o comunidad.

No se encontraron calendarios por parroquia en la web de EMAC, en El Mercurio (API, búsqueda «recolección
parroquia») ni en búsquedas generales de las juntas parroquiales. La app y la página de la basura por
calle dicen la regla general fuera de las 8 zonas.

**Contradicción conocida:** la web de EMAC dice que BIOEMAC abre todos los feriados; la prensa de 2026 lo
reporta cerrado en feriados. Manda la prensa reciente.

## Cortes de luz (Centro Sur)

| Fuente | Qué tiene | Estado | Cómo se lee |
|---|---|---|---|
| [Suspensiones programadas](https://www.centrosur.gob.ec/suspensiones-programadas/) | PDF diario con los cortes por sector | Muerta desde el 8 de julio de 2026 | Automática (Morlaco avisa que no publica) |
| [Programación de cortes](https://www.centrosur.gob.ec/intermedia-programacion/) | PDF sueltos desde octubre de 2026 | Activa, pero solo con cortes de Morona Santiago | Automática |
| [Trabajos programados](https://www.centrosur.gob.ec/trabajos-programados/) | Nada: la página está vacía | Vacía | — |
| API de WordPress de Centro Sur (`/wp-json/wp/v2/media`, `/pages`) | Avisa de cualquier PDF o página nueva | Pública | Automática |
| [Ministerio de Ambiente y Energía](https://www.ambienteyenergia.gob.ec/mantenimientoseedprogramados/) | Un PDF por empresa en las jornadas nacionales de mantenimiento | Ocasional; la última, 17 de octubre de 2026, sin Cuenca | Se podría vigilar |
| El Mercurio (API de WordPress pública) | Cortes no programados y avisos que Centro Sur no publica en su web | Al día | Señal, a mano |
| X y Facebook @centrosurec, WhatsApp 096 120 3354, línea 136 | Probablemente el canal más completo | Al día | No se puede leer automáticamente: remitir |

**Lo que pasa hoy:** ninguna web oficial publica de forma regular los cortes programados de Cuenca. Entre julio
y noviembre de 2026 los cortes en Cuenca fueron no programados (desconexiones pedidas por el CENACE el 13 y 14
de octubre, un corte en el Centro Histórico el 15). Para el mantenimiento de mediados de octubre, Centro Sur
avisó cortes de hasta cuatro horas diarias hasta el 19 de octubre, sin publicar los sectores en su web. Por eso
Morlaco no dice "no hay cortes": dice desde cuándo Centro Sur no publica y remite a sus redes y a su línea.

## Cortes de agua (ETAPA EP)

| Fuente | Qué tiene | Estado | Cómo se lee |
|---|---|---|---|
| [Cortes programados](https://www.etapa.net.ec/noticias/cortes-programados/) en la web de ETAPA | Avisos como imagen, sin texto | Muerta desde febrero de 2025 | — |
| Servicios ArcGIS de ETAPA (`geo.etapa.net.ec`) | Subsectores de agua potable (para dibujar un corte), puntos de pilas y aceite | Públicos, sin cortes | Automática para los mapas |
| El Mercurio | Cada aviso con fecha, sectores, horario y motivo; de 1 a 3 al mes | Al día; el último, Turi, 13 de octubre de 2026 | A mano (o detectar avisos en su API) |
| Redes de ETAPA y línea 188 | Canal original, según la prensa | Al día | No se puede leer automáticamente: remitir |

**Cómo lo usa Morlaco:** el bot busca cada día en la API de El Mercurio las notas cuyo título anuncia un
corte de agua en Cuenca y abre un aviso en GitHub (etiqueta `corte-agua`) por cada una. Las que citan a
ETAPA se muestran enseguida en la app y en la web, marcadas "por confirmar" y con el enlace a la nota. Una persona
lee la nota y copia el corte a `datos/manual/agua.json` (pasa a mostrarse como confirmado), o lo descarta
(deja de mostrarse). No existe un canal oficial que se pueda leer automáticamente.

Hasta noviembre de 2026 nada se publicaba sin esa revisión. Se cambió porque ETAPA anuncia por la tarde
cortes para la mañana siguiente: el del 20 de noviembre pasó entero sin salir. Un aviso sin
confirmar, dicho como tal, sirve más que un corte confirmado que llega tarde.

## Farmacias de turno (ARCSA)

| Fuente | Qué tiene | Estado | Cómo se lee |
|---|---|---|---|
| [Turnos de farmacias](https://www.controlsanitario.gob.ec/turnos-de-farmacias/), PDF mensual de Azuay | Farmacias de turno por semana, con dirección y teléfono | Al día; el de noviembre llega al 28 | Automática, diaria |

**Ojo:** el PDF tiene errores de la propia fuente (años mal escritos, farmacias de otros cantones). Morlaco
corrige lo evidente y pide llamar antes de ir. Si un mes ARCSA tarda en publicar, la app y la web se quedan
sin turno y lo dicen.

ARCSA solo publica las de turno (unas 13 por semana), que son las que abren de noche. De día casi todas
atienden, así que la app muestra también **todas las farmacias que tiene OpenStreetMap** (unas 345 en
noviembre de 2026), en `datos/ciudad/farmacias.json`, que se baja cada lunes con las calles. Pocas tienen
horario (unas 26) y ninguna está marcada como abierta las 24 horas, así que de noche mandan las de turno. Una
farmacia de OpenStreetMap se marca "de turno esta semana" solo si se llama parecido a una de turno ubicada
en su esquina exacta, a menos de 200 m. Las que falten se pueden agregar en OpenStreetMap y Morlaco las toma
el lunes siguiente.

Como OpenStreetMap lo edita cualquiera, cada lunes se compara la lista nueva con la publicada
(`src/morlaco/pharmacy_watch.py`):

- Las farmacias nuevas, quitadas o con otro nombre, horario o teléfono salen en el aviso de revisión de
  GitHub, con el enlace a su historial en OpenStreetMap. Si alguna es falsa, se deshace allí.
- Si en una semana llegan más de 20 nuevas, o se quitan más de 20, esas no se publican (puede ser un ataque
  o un error grande): quedan detenidas y el aviso lo dice.
- Revisado todo, se pone la fecha del día en `revisado` de `datos/manual/farmacias.json`. El aviso deja de
  insistir enseguida y lo detenido se publica en la siguiente actualización semanal.

## Buses y tranvía

| Fuente | Qué tiene | Estado | Cómo se lee |
|---|---|---|---|
| [Cuenca en Datos](https://cuencaendatos.cuenca.gob.ec): recorridos | Puntos por los que pasa cada línea | Abril de 2026 | Automática, semanal |
| Cuenca en Datos: rutas y horarios | Horario e intervalo de cada línea | Marzo de 2025 | Automática, semanal |
| Cuenca en Datos: trazados (shapefile) | Geometría de cada línea | Septiembre de 2022 | Automática, semanal |
| Cuenca en Datos: paradas | Paradas con coordenadas | Abril de 2025 | Automática, semanal |
| [IDE del Municipio](https://ide.cuenca.gob.ec/geoserver/ows?service=WFS&request=GetCapabilities) (WFS, capas `ide:dmt_lineaN` y `dahp_movilidad:paradas_bus_total`) | 38 líneas con trazado, horario e intervalos; 1.303 paradas | Sin fecha; no tiene los cambios de septiembre de 2026 | Automática, semanal, solo para las líneas 4 y 27 (ver abajo) |
| [PDF de cada línea](https://www.cuenca.gob.ec/content/recorrido-linea-de-buses) en la web del Municipio | Mapa de cada recorrido | Abril de 2025 | Consulta |
| El Mercurio | Ampliaciones de septiembre de 2026, cambios de octubre, pasaje | Al día | A mano |
| [API del tranvía](https://tranvia.cuenca.gob.ec/) | Estaciones con coordenadas | Al día | Automática, diaria |

**IDE frente a Cuenca en Datos (comparado el 2026-11-19):**

- **Trazados.** Los 78 trazados principales de la IDE coinciden con los del shapefile de 2022: mismos nombres,
  misma longitud y menos de 6 m de diferencia. La IDE no trae los 104 alargues y variantes del shapefile. Hay dos
  excepciones. La línea 4 de la IDE pasa por el Mall del Río y el IESS, como el recorrido de abril de 2026. La del
  shapefile pasa por la Feria Libre y mide 23,5 km aunque su atributo dice 16,9 km. La línea 27 difiere en unos
  230 m, en el retorno: la de la IDE sube por la Tarqui hasta la Pío Bravo, como dice el recorrido de 2026
  ("Tarqui y Sangurima"), y la del shapefile se desvía por la Estévez de Toral. Desde el 2026-11-19 las líneas 4
  y 27 se toman de la IDE. El alargue de la 4 a Narancay Alto sigue saliendo del shapefile: sale y vuelve a la
  plataforma de Narancay, donde empieza el trazado de la IDE.
- **Alargues como variantes (2026-11-20).** El shapefile solo trae el tramo extra de cada alargue, a veces en dos
  piezas (ida hasta el barrio y vuelta), y en los de terminal el rótulo de sentido no siempre es el del bus. La
app junta las piezas que se continúan y las pega a la ruta normal
  donde encajan, como desvío, prolongación o comienzo. Los que no tocan su línea se unen a ella al generar los
  datos (`join_extensions` en `src/morlaco/sources/route_shapes.py`) por las calles del índice de OpenStreetMap: el
  camino más corto que menos cambia de calle, de 3 km como mucho, anotado en `union_calles_m`. La 8 a Dolorosa
  empieza en De los Ladrilleros y se une por el Camino del Tejar (unos 2 km), como hace el bus; la 18 a Yunga
  queda a más de 3 km y no se muestra. Las variantes entran en "¿qué bus me lleva?" como opción aparte, solo si
  ahorran caminar. Los recorridos oficiales de 2026 no mencionan los alargues ni hay datos de qué buses los
  hacen; la app lo avisa. Pedir el recorrido real a la EMOV.
- **Horarios.** Coinciden en 34 de 38 líneas. Difieren en la 7, la 11B, la 17 y la 100; el CSV de marzo de 2025
  parece más nuevo (la 100 tiene intervalos más cortos).
- **Paradas.** Son conjuntos distintos. La IDE tiene 1.303 paradas, con foto, número de líneas y frecuencia, pero
  sin decir qué líneas paran (solo la capa `dahp_paradas_de_bus_ch` lo dice, para 140 paradas del Centro
  Histórico). Solo 141 de las 382 paradas del portal tienen una de la IDE a menos de 30 m. La licencia de la IDE
  no está indicada. Desde el 2026-12-04 `buses/paradas.geojson` suma a las del portal las de la IDE sin una del
  portal a menos de 30 m (unas 1.150; campo `fuente`), y las líneas que paran salen de la cercanía al
  recorrido, como antes. Si la IDE no responde, quedan sus paradas ya publicadas. En el GTFS, dos paradas
  seguidas a menos de 60 m (los dos lados de una esquina) quedan en una.
- **Sentidos.** En la IDE cada trazado lleva el horario del sentido hacia el que va. En las líneas 10, 13, 13B y
  27, el CSV de horarios llama "ida" al sentido que el shapefile llama "retorno". Desde el 2026-11-19 el GTFS
  empareja cada horario con el trazado que termina en su destino, no por la etiqueta.

**Sin fuente abierta:** las ampliaciones de siete líneas desde el 1 de septiembre de 2026 y los cambios de
octubre (solo descritos en prensa); posiciones de buses en tiempo real; un feed GTFS oficial (no hay ninguno de
Ecuador en Mobility Database ni en Transitland). La app Movilízate es de la Cámara de Transporte y Moovit tiene
datos propios: ninguna los publica abiertos.

## Calidad del aire (EMOV EP)

| Fuente | Qué tiene | Estado | Cómo se lee |
|---|---|---|---|
| API de la [Red de Monitoreo](https://caire.emov.gob.ec/) (`/datos/ica/obtener`) | Índice horario de 3 estaciones, con coordenadas y recomendación | Al día, con 1 a 2 horas de retraso | En vivo, desde la app |
| Índice UV (`/datos/iuv/obtenerUltimoIuv`) y temperatura (`/datos/datos/obtenerUltimosMeteorologico`) | Último valor de la estación del Centro Histórico | Al día | En vivo, desde la app |
| Microsensores (`/datos/ica/obtenerIcaMicro`) | 7 sensores de bajo costo | Al día | No se usa todavía |

**Ojo:** API sin documentar ni licencia explícita; el servidor envía el certificado sin el intermedio (falla en
Python y Node, funciona en los navegadores); el certificado vence el 24 de enero de 2027.

## Servicios cerca de ti (portal Cuenca en Datos)

| Conjunto | Qué tiene | Estado | Cómo se lee |
|---|---|---|---|
| [Zonas Wifi](https://cuencaendatos.cuenca.gob.ec/dataset/zonas-wifi) | 123 puntos con dirección y horario de uso | Octubre de 2026 | Automática, semanal |
| [Mercados](https://cuencaendatos.cuenca.gob.ec/dataset/mercados) | 19 mercados con horario | Abril de 2025 | Automática, semanal |
| [Lugares de acopio de pilas usadas](https://cuencaendatos.cuenca.gob.ec/dataset/lugares-de-acopio-de-pilas-usadas-puntos) | 130 puntos con teléfono (coordenadas UTM) | Marzo de 2025 | Automática, semanal |
| [Equipamiento de Seguridad](https://cuencaendatos.cuenca.gob.ec/dataset/equipamiento-de-seguridad) | Destacamentos de la Guardia Ciudadana con teléfono y horario | Junio de 2025 | Automática, semanal |
| Centros de salud, Acción Social, Parques | Ubicación, horario y contacto | 2022 a 2025 | No se usan todavía |

**Ojo:** las coordenadas vienen con formatos distintos y errores (separadores de miles, cifras perdidas). Se
corrigen o se descartan; los mercados se pueden ubicar por su esquina porque su dirección es un cruce de
calles.

## Calles y movilidad (OpenStreetMap)

| Fuente | Qué tiene | Estado | Cómo se lee |
|---|---|---|---|
| API Overpass de OpenStreetMap | Calles con nombre, BiciPública, ciclovías, carga eléctrica | Al día | Automática, semanal |
| BiciCuenca (`bicicuenca.com`) | Disponibilidad de bicicletas | Certificado vencido desde el 13 de octubre de 2026 | No se usa |

## Prensa: cómo usarla

El Mercurio es hoy la fuente más completa para lo que las instituciones anuncian solo en redes: cortes de agua,
cortes de luz no programados, cambios de buses, pasaje y feriados. Su API de WordPress es pública
(`https://elmercurio.com.ec/wp-json/wp/v2/posts?search=…&after=…`).

Reglas para usarla en Morlaco:

1. Solo datos que la nota atribuye a la institución ("ETAPA informó…"), nunca opiniones ni estimaciones.
2. Citar la nota con su enlace y fecha.
3. Ponerle fecha de caducidad al dato.
4. Si dos notas se contradicen, manda la más reciente y se anota la duda.

## Añadidas el 21 de noviembre de 2026

| Fuente | Qué da | Cómo se usa |
|---|---|---|
| [OpenStreetMap, vía Overpass](https://overpass-api.de/) | Rieles del tranvía; parroquias, barrios y urbanizaciones con nombre | Automática: los rieles con la fuente `tranvia` (diaria) y los barrios con `calles` (semanal). De ahí salen `datos/buses/tranvia-recorrido.geojson` y `datos/ciudad/barrios.json` |
| [El Mercurio, API pública](https://elmercurio.com.ec/cuenca/) | Notas que anuncian cierres de vías y cortes de energía | Automática, en la misma pasada que los avisos de agua. Sin revisar: la app las muestra con su enlace (`datos/movilidad/cierres.json`, `datos/luz/avisos.json`) |
| [Open-Meteo](https://open-meteo.com/) | Probabilidad de lluvia por horas | `clima/lluvia.json` (fuente `lluvia`), unas cuatro veces al día y siempre para el centro de Cuenca; la app se lo pide en vivo solo si esa copia falta o es vieja |
| Páginas oficiales de cada entidad | Enlaces para trámites, pagos y reclamos | A mano, en `datos/manual/tramites.json` |
| [OpenStreetMap, vía Overpass](https://overpass-api.de/) | Hospitales y centros de salud | Automática, con `calles` (semanal): `datos/ciudad/salud.json` |
| [OpenStreetMap, vía Overpass](https://overpass-api.de/) | Contornos de las 15 parroquias urbanas y las 21 rurales | Automática, con la fuente `parroquias` (semanal): `datos/ciudad/parroquias.geojson`. Los contornos de Hermano Miguel y Machángara no tienen nombre en OpenStreetMap: son los dos que sobran, y dentro caen Las Orquídeas y Challuabamba |

No se encontró una fuente abierta con los días de feria de cada mercado, los horarios de las oficinas
municipales ni la disponibilidad en vivo de la
BiciPública (el portal Cuenca en Datos solo tiene sus estaciones): por eso la app no los muestra. Los puntos de
recarga de la tarjeta se tomaron una vez del mapa del Consorcio SIR (`datos/ciudad/recargas.geojson`).

