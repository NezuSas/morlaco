<h1 align="center">
  <img src="web/images/icon.svg" alt="" width="72" height="72"><br>
  Morlaco
</h1>

<h3 align="center">La basura, los buses, los cortes de agua y luz y las farmacias de turno de Cuenca, Ecuador: la app Cuenca Hoy y sus datos abiertos.</h3>

<p align="center">
  <a href="https://nezusas.github.io/morlaco/web/"><b>Conocer la app</b></a> |
  <a href="https://nezusas.github.io/morlaco/web/datos.html">Datos abiertos</a> |
  <a href="CONTRIBUTING.md">Colaborar</a> |
  <a href="https://github.com/NezuSas/morlaco/issues/new/choose">Avisar de un error</a>
</p>

<table>
  <tr>
    <td width="25%"><img src="web/images/day-today.webp" alt="La pantalla Hoy de Cuenca Hoy: cuándo pasa el camión de la basura, su parada de bus con las líneas que pasan y la farmacia de turno más cercana"></td>
    <td width="25%"><img src="web/images/day-garbage.webp" alt="La semana de la basura: qué días pasa el camión y qué bolsa sacar cada día"></td>
    <td width="25%"><img src="web/images/day-buses.webp" alt="Las líneas de bus cerca de su parada, con cada cuánto pasan y su primer y último bus"></td>
    <td width="25%"><img src="web/images/night-notices.webp" alt="Los avisos de la semana en modo oscuro: cortes, feriados y cierres de vías"></td>
  </tr>
</table>

Morlaco reúne en un solo lugar lo que hoy hay que buscar en seis sitios distintos para vivir en Cuenca:
cuándo pasa el camión de la basura, si van a cortar el agua o la luz, qué farmacia está de turno, qué bus
sirve y cómo está el aire. Tiene tres partes:

- **La app Cuenca Hoy**, para Android. Muy pronto en Google Play. Su código está en un repositorio aparte, privado; usa los datos de este.
- **Los datos abiertos**, en [`datos/`](datos/): archivos que se actualizan solos cada día y que cualquiera
  puede usar.
- **La web**, en [`web/`](web/): la portada que invita a usar la app, los días de la basura por calle, la página de datos abiertos, un cartel
  para imprimir y páginas simples con los horarios de la basura por zona.

No pide cuenta, no tiene publicidad y no guarda nada de nadie en ningún servidor. Los datos salen de
fuentes públicas y quedan aquí, abiertos.

> Morlaco **no es un servicio oficial** ni está afiliado a EMAC EP, Centro Sur, ETAPA EP ni al GAD
> Municipal de Cuenca. Cada archivo indica de dónde salió. Ante cualquier duda, manda la fuente oficial.

## Contenido

**Para usar la app y la web**

- [La app Cuenca Hoy](#la-app-cuenca-hoy)
- [La web](#la-web)
- [Privacidad](#privacidad)
- [De dónde salen los datos](#de-dónde-salen-los-datos)
- [In English](#in-english)

**Para usar los datos**

- [Qué datos hay](#qué-datos-hay)
- [Buses en formato GTFS](#buses-en-formato-gtfs)

**Para entender o cambiar el proyecto**

- [Cómo está hecha la web](#cómo-está-hecha-la-web)
- [Uso](#uso)
- [Desarrollo](#desarrollo)
- [Próximos pasos](#próximos-pasos)
- [Quién lo hace](#quién-lo-hace), [Colaborar](#colaborar) y [Licencia de los datos](#licencia-de-los-datos)

## La app Cuenca Hoy

La persona elige su calle o su barrio una sola vez (o toca «Usar mi ubicación») y la app le dice lo de su
calle, en cuatro pestañas:

| Pestaña | Lo que le dice |
|---|---|
| **Hoy** | Si pasa hoy el camión de la basura y a qué hora, qué bolsa sacar, su parada de bus con las líneas que pasan y cuándo sale el próximo, la farmacia de turno más cercana, la lluvia, la temperatura y si hay cortes de agua. |
| **Buses** | «¿A dónde va?»: hasta tres formas de llegar, con un bus directo, el tranvía, un cambio de línea o a pie. Las líneas que pasan cerca de su parada, cada cuánto pasan y a qué hora sale el primero y el último. |
| **Mapa** | Su casa, sus paradas, las zonas de la basura, las farmacias de turno, los mercados y el hospital más cercano; se pueden sumar el tranvía, los puntos de recarga de la tarjeta, la BiciPública y el WiFi gratis. |
| **Avisos** | Los cortes de agua de ETAPA, los de luz de Centro Sur, los feriados y los cierres de vías de la semana, cada uno con su fuente. |

Además:

- **La alarma de la basura**: un aviso una hora antes de que pase el camión, los días de su zona, aunque la
  app esté cerrada.
- **Widgets** para la pantalla de inicio: la hora del camión, qué bolsa toca y los buses de su parada.
- **Funciona sin internet** con los últimos datos guardados, y lo dice («Datos guardados del…»).
- **Español e inglés**, y **modo claro y oscuro**.

Los buses no se ven en vivo: en Cuenca no hay GPS público de los buses, así que la app usa la frecuencia
oficial de cada línea.

## La web

- **La portada**, <https://nezusas.github.io/morlaco/web/>: cuenta qué hace la app, con capturas de día o de
  noche según el modo del teléfono, y en español o [inglés](https://nezusas.github.io/morlaco/web/en/).
- **[La basura en su calle](https://nezusas.github.io/morlaco/web/basura.html)**: se escribe la calle y dice
  los días y la hora del camión. Sirve en cualquier teléfono, también en el iPhone.
- **[Datos abiertos](https://nezusas.github.io/morlaco/web/datos.html)**: cada archivo de `datos/`, qué trae,
  de dónde sale y cómo usarlo.
- **Un [cartel con código QR](https://nezusas.github.io/morlaco/web/cartel.html)** para la puerta de un
  edificio, una tienda o la casa comunal. Invita a la app y, si se elige una zona, trae el horario de la
  basura.
- **Páginas simples** para quien llega desde un buscador: el
  [horario de la basura por zona](https://nezusas.github.io/morlaco/web/info/), las farmacias de turno y los
  cortes de agua.
- **Calendarios** para suscribirse desde Google Calendar, el iPhone u Outlook: la recolección de cada zona,
  los cortes de agua y los feriados (los `.ics` de `datos/`).

Hasta diciembre de 2026 la web era un mapa con la respuesta para cada calle. Ese trabajo pasó a la app y la
web quedó como portada.

## Privacidad

- **No hay cuentas, cookies ni analítica**, ni en la app ni en la web.
- La app guarda **solo en el teléfono** la calle elegida, el idioma y la alarma. La
  ubicación se usa solo con permiso y con la app abierta (para proponer su casa, mostrarle dónde está en el
  mapa y seguir una ruta), y la app no la envía a nadie.
- Las calles se buscan **dentro de la app**: lo que escribe la persona no sale del teléfono.
- Los datos se bajan de `nezusas.github.io`, los mismos para todos, sin decir de qué calle se trata.
- La calidad del aire se pide a la EMOV **sin enviar la ubicación**: la EMOV devuelve todas sus estaciones y
  la app elige la más cercana. La lluvia se pide a Open-Meteo siempre para el mismo punto, el centro de
  Cuenca.
- El mapa pide sus imágenes a OpenFreeMap, como cualquier mapa en línea: OpenFreeMap ve qué parte de la ciudad
  se mira.
- La web solo recuerda el idioma elegido, en el navegador. La calle que se busca en la página de la basura
  tampoco sale del teléfono.

## De dónde salen los datos

Todo sale de **fuentes oficiales y públicas** y, cuando una institución solo lo anuncia en redes, de la
**prensa local** que la cita. Los cortes de agua los confirma una persona; hasta entonces salen «por
confirmar». Los cierres de vías y los cortes de luz de la prensa salen sin revisar, con el enlace a la nota.
Las calles y parte de las farmacias son de OpenStreetMap.

| Servicio | Fuente | Qué tan al día está |
|---|---|---|
| Recolección de basura | EMAC EP, mapa de zonas | Se revisa todos los días |
| Cortes de luz | Centro Sur, suspensiones programadas | Se revisa todos los días, pero **Centro Sur no actualiza su cronograma desde julio de 2026**; la app lo dice |
| Cortes de agua | ETAPA EP, a través de El Mercurio | Se busca todos los días. Lo que cita a ETAPA se muestra enseguida como "por confirmar"; una persona lo revisa después |
| Farmacias de turno | ARCSA, lista mensual de Azuay | Se revisa todos los días |
| Las demás farmacias | OpenStreetMap | Se revisa cada lunes |
| Buses | GAD Municipal, portal Cuenca en Datos | Horarios de 2025 y recorridos de 2022: manda el letrero del bus |
| Tranvía | Tranvía de Cuenca | Se revisa todos los días |
| Aire y temperatura | Red de Monitoreo de la EMOV EP | En vivo, cada vez que se abre la app |
| Lluvia | Open-Meteo, para el centro de Cuenca | En vivo, cada vez que se abre la app |
| Calles, ciclovías, BiciPública | OpenStreetMap | Se revisa cada lunes |

El mapa completo de dónde está cada dato, qué tan al día está y qué no tiene fuente vive en
[`docs/sources.md`](docs/sources.md). Los detalles y los errores conocidos de cada fuente están más abajo, en
[Lo que hay que saber de cada fuente](#lo-que-hay-que-saber-de-cada-fuente).

## In English

Morlaco brings together what's happening today on your street in Cuenca, Ecuador: when the garbage truck
comes, planned water and power cuts, on-duty pharmacies, nearby buses, the tram and air quality. It is made
of three parts: **Cuenca Hoy**, a free Android app with no account (coming soon to Google Play), in Spanish
and English; the open data; and a [website](https://nezusas.github.io/morlaco/web/) that introduces the app,
with simple [pages](https://nezusas.github.io/morlaco/web/info/en/) for each garbage zone, on-duty pharmacies
and water cuts, and a [printable poster](https://nezusas.github.io/morlaco/web/cartel.html?lang=en) with a
QR code.

All the data is open: static JSON, GeoJSON, GTFS and iCalendar files at
`https://nezusas.github.io/morlaco/datos/`, readable from any program or website (open CORS) and updated
every day. The [open data page](https://nezusas.github.io/morlaco/web/datos.html) explains how to use them,
and the [catalogue](https://nezusas.github.io/morlaco/datos/indice.json) describes every file in Spanish and
English. Field names are in Spanish. Each file keeps its source's license (see below); what Morlaco compiles by
hand is CC BY 4.0. Morlaco is built and maintained by [Nezu S.A.S.](https://www.nezuecuador.com/) in Cuenca
and is not an official service.

## Qué datos hay

Los datos limpios se publican como archivos estáticos para que cualquiera construya encima: una web, un
bot, una app o un análisis.

| Archivo | Qué contiene | Fuente |
|---|---|---|
| [`datos/recoleccion/zonas.geojson`](datos/recoleccion/zonas.geojson) | Las 8 zonas de recolección de basura (polígonos) con sus días, horario y día de recolección de reciclables | [EMAC EP, mapa de zonas](https://emac.gob.ec/mapa-zonas-de-recoleccion/) |
| [`datos/recoleccion/calendarios/zona-N.ics`](datos/recoleccion/calendarios/) | Un calendario por zona (iCalendar) con los días de recolección, el día de la funda celeste y un aviso una hora antes, para suscribirse desde Google Calendar, el iPhone u Outlook | Generado a partir de las zonas de EMAC EP |
| [`datos/luz/suspensiones.json`](datos/luz/suspensiones.json) | Suspensiones programadas del servicio eléctrico: alimentador, dirección, hora de inicio y de fin, trabajo. En `otras_publicaciones`, los cronogramas sueltos recientes: fecha, provincias y si mencionan Cuenca | [Centro Sur, suspensiones programadas](https://www.centrosur.gob.ec/suspensiones-programadas/) y [programación de cortes](https://www.centrosur.gob.ec/intermedia-programacion/) |
| [`datos/buses/rutas.json`](datos/buses/rutas.json) | Líneas de bus con compañía, origen, destino, horario e intervalo entre buses (lunes a viernes, sábados, domingos) | [Cuenca en Datos](https://cuencaendatos.cuenca.gob.ec/dataset/f15c8808-0d12-4f97-bfd4-3b2f85ea84d1) |
| [`datos/buses/turnos.json`](datos/buses/turnos.json) | Primer y último bus de cada línea según la tabla del comunicado del 1 de octubre de 2025 (el servicio de noche termina hacia las 20:00). La app la usa solo para recortar el último bus de `rutas.json` | [Consorcio SIR Cuenca](https://sircuenca.com/index.php/es/j-stuff/18-noticias) |
| [`datos/buses/parroquiales.json`](datos/buses/parroquiales.json) | Líneas a las parroquias: empresa, paradas en orden (por nombre) y primer y último bus cuando el PDF de la ruta lo trae | [Consorcio SIR Cuenca](https://sircuenca.com/index.php/es/features/empresas-de-transporte) |
| [`datos/buses/recorridos.json`](datos/buses/recorridos.json) | Puntos por los que pasa cada línea, en orden, de ida y de retorno: en `sentidos`, tal como los publica el municipio; en `pasa_por`, con el nombre pulido para mostrarlos | [Cuenca en Datos](https://cuencaendatos.cuenca.gob.ec/dataset/4c727738-890e-445c-9b20-32df271db766) |
| [`datos/buses/lineas.geojson`](datos/buses/lineas.geojson) | Recorrido de las 38 líneas de bus, los alimentadores y el tranvía en cada sentido, con sus alargues | [Cuenca en Datos](https://cuencaendatos.cuenca.gob.ec/dataset/f15c8808-0d12-4f97-bfd4-3b2f85ea84d1) |
| [`datos/gtfs/cuenca-buses.zip`](datos/gtfs/cuenca-buses.zip) | **Feed GTFS** de los buses urbanos (38 líneas, frecuencias de lunes a viernes, sábados y domingos), validado sin errores con el validador oficial de MobilityData | Generado a partir de los datos del municipio |
| [`datos/buses/paradas.geojson`](datos/buses/paradas.geojson) | Paradas de bus con coordenadas corregidas y si tienen señal (paleta) | [Cuenca en Datos](https://cuencaendatos.cuenca.gob.ec/dataset/d98292ca-7c70-422a-ac6f-1b43194ff5ba) |
| [`datos/buses/tranvia.geojson`](datos/buses/tranvia.geojson) | Las 20 estaciones del tranvía, con un punto por andén y el sentido en que para en cada una | [Tranvía de Cuenca](https://tranvia.cuenca.gob.ec/) |
| [`datos/manual/transporte.json`](datos/manual/transporte.json) | **Mantenido a mano**: pasaje del bus y del tranvía, cambios de líneas de 2026 (con fecha de caducidad) y frecuencia del tranvía, cada dato con su fuente | Comunicados del municipio publicados en [El Mercurio](https://elmercurio.com.ec/cuenca/) |
| [`datos/ciudad/cerca.geojson`](datos/ciudad/cerca.geojson) | Zonas WiFi gratis, mercados (con horario), puntos para dejar pilas usadas y destacamentos de la Guardia Ciudadana (con teléfono), con las coordenadas corregidas | [Cuenca en Datos](https://cuencaendatos.cuenca.gob.ec) |
| [`datos/ciudad/recargas.geojson`](datos/ciudad/recargas.geojson) | Locales donde se recarga la tarjeta del bus y del tranvía: solo el nombre y la ubicación (la fuente no trae dirección ni horario). Se tomó una vez; no se actualiza solo | [Consorcio SIR, mapa de puntos de recarga](https://sircuenca.com/) |
| [`datos/agua/avisos.json`](datos/agua/avisos.json) | Notas de prensa de las últimas tres semanas que anuncian un corte de agua, **por confirmar**, con la fecha y el horario del corte cuando la nota los dice. La app muestra las que citan a ETAPA, marcadas «por confirmar» | [El Mercurio](https://elmercurio.com.ec/cuenca/) |
| [`datos/manual/agua.json`](datos/manual/agua.json) | **Mantenido a mano**: cortes de agua confirmados (fecha, horario, sectores y la nota de prensa que cita a ETAPA) y las notas descartadas | El Mercurio, a partir de [`datos/agua/avisos.json`](datos/agua/avisos.json) |
| [`datos/manual/basura.json`](datos/manual/basura.json) | **Mantenido a mano**: qué pasa con la recolección en feriados, qué va en la funda celeste y dónde llevar orgánicos, vidrio, escombros, pilas y objetos grandes, cada dato con su fuente | Páginas de [EMAC EP](https://emac.gob.ec) y [ETAPA EP](https://www.etapa.net.ec) y comunicados en prensa |
| [`datos/manual/feriados.json`](datos/manual/feriados.json) | **Mantenido a mano**: los próximos días de descanso en Cuenca (feriados nacionales, el local de Cuenca y las suspensiones de jornada por decreto), ya en el día en que se descansa, cada uno con su fuente | Decretos y calendario oficial publicados en prensa |
| [`datos/feriados/avisos.json`](datos/feriados/avisos.json) | Notas de prensa de los últimos 30 días que anuncian un día de descanso, un feriado decretado o un traslado, **por revisar** (la app no las muestra) | [El Mercurio](https://elmercurio.com.ec/) |
| [`datos/ciudad/parroquias.geojson`](datos/ciudad/parroquias.geojson) | El contorno de las 15 parroquias urbanas y las 21 rurales, para saber a cuál pertenece una casa. No es el límite legal | [OpenStreetMap](https://www.openstreetmap.org/) |
| [`datos/calles/calles.geojson`](datos/calles/calles.geojson) | Las calles de Cuenca con nombre (unas 2.800), con su trazado simplificado y sus nombres alternativos, para buscar direcciones e intersecciones | [OpenStreetMap](https://www.openstreetmap.org) |
| [`datos/farmacias/turnos.json`](datos/farmacias/turnos.json) | Farmacias de turno de Cuenca por semana (de 06:00 a 06:00), con dirección legible y teléfono para llamar | [ARCSA, turnos de farmacias](https://www.controlsanitario.gob.ec/turnos-de-farmacias/) |
| [`datos/movilidad/`](datos/movilidad/) | Estaciones de BiciPública (BiciCuenca) con su capacidad, ciclovías (separadas o carriles pintados) y puntos de carga para autos eléctricos (públicos, para clientes o privados) | [OpenStreetMap](https://www.openstreetmap.org) |
| [`datos/estado.json`](datos/estado.json) | Cuándo se actualizó cada fuente por última vez y si hubo errores | — |
| [`datos/indice.json`](datos/indice.json) | **Catálogo** legible por programas: cada archivo con su descripción, sus campos principales, su frecuencia, su fuente y su licencia | — |

### Usar los datos desde otro programa

Todos los archivos se pueden leer directamente desde `https://nezusas.github.io/morlaco/datos/...`, por ejemplo
<https://nezusas.github.io/morlaco/datos/recoleccion/zonas.geojson>, sin claves ni registro y también desde
otra página web (el servidor envía `Access-Control-Allow-Origin: *`). La página
[**Datos abiertos**](https://nezusas.github.io/morlaco/web/datos.html) los explica con ejemplos.

**Estabilidad (versión 1).** Los campos que lista el catálogo no cambian de nombre ni de tipo, ni desaparecen,
sin aviso; se pueden añadir campos nuevos, así que un programa debe ignorar los que no conozca. Un cambio
incompatible sube `version` en `indice.json` y se anuncia aquí al menos 30 días antes. El catálogo sale de
[`src/morlaco/catalog.py`](src/morlaco/catalog.py) y una prueba comprueba que describa todo lo que se publica.

### Ejemplo: una zona de recolección

```json
{
  "zona": 4,
  "nombre": "Zona 4",
  "dias": ["lunes", "miércoles", "viernes"],
  "dias_iso": [1, 3, 5],
  "desde": "20:00",
  "hasta": "24:00",
  "dia_reciclaje": "miércoles"
}
```

Para saber la zona de una dirección, basta con comprobar en qué polígono cae su coordenada. Por ejemplo, el
Parque Calderón está en la zona 4.

### Lo que hay que saber de cada fuente

En [`docs/sources.md`](docs/sources.md) está el mapa completo: para cada servicio, dónde se publica hoy, qué
tan al día está, si se puede leer automáticamente y qué no tiene fuente.

- **Recolección (EMAC).** Viene del mapa de Google que EMAC publica en su web. Según EMAC, la funda
  celeste (reciclables) se recoge los miércoles o los jueves; `dia_reciclaje` indica cuál toca en cada zona.
  Con las mismas zonas se generan los calendarios `.ics`: quien se suscribe recibe los cambios de horario
  sin hacer nada, porque su app vuelve a leer el archivo cada día.
- **Feriados y dónde llevar cada cosa (a mano).** EMAC no lo publica en datos abiertos, así que
  [`datos/manual/basura.json`](datos/manual/basura.json) se edita a mano a partir de sus páginas, las de ETAPA
  y lo que informa a la prensa antes de cada feriado. El aviso de feriados tiene fecha `hasta`. Lo que la
  fuente no dice (por ejemplo, un servicio para muebles viejos) se dice tal cual, sin completar.
- **Próximos días de descanso (a mano).** [`datos/manual/feriados.json`](datos/manual/feriados.json) lista
  cada día en que se descansa, ya trasladado según la Ley de Feriados, con su fuente. La app muestra el
  próximo en Avisos cuando faltan tres semanas o menos, y la revisión diaria avisa un mes
  antes de que se acabe la lista. Los días de descanso por decreto se anuncian con solo dos o tres semanas:
  cada lunes, `morlaco update feriados` busca en El Mercurio las notas que anuncian uno y las guarda en
  `datos/feriados/avisos.json` sin mostrarlas. La revisión diaria lista las publicadas desde la última
  revisión de la lista hasta que una persona añade el día, con la nota como fuente, o pone el enlace en
  `descartados`.
- **Cortes de luz (Centro Sur).** Se leen de los PDF diarios que Centro Sur publica. Las direcciones son texto
  tal como lo escribe Centro Sur, sin coordenadas. **En noviembre de 2026 la página de Centro Sur no se
  actualizaba desde julio**: revisa `metadata.ultima_publicacion` antes de fiarte de estos datos. Desde octubre de 2026 Centro
  Sur publica además cronogramas sueltos (carteles en PDF, sin tabla) en su página "Programación de cortes";
  Morlaco los busca allí y en la biblioteca de medios del sitio (API de WordPress) y anota de qué día son, de
  qué provincias hablan y si mencionan Cuenca. Si uno menciona Cuenca, Morlaco lo avisa y enlaza el PDF.
- **Tranvía.** Las estaciones salen de la API pública que usa su web. El horario en vivo de la web llega por un
  canal no documentado y no se usa; se muestra la frecuencia publicada (cada 8 minutos entre semana y 15 los
  fines de semana, desde octubre de 2025).
- **Pasaje y cambios de líneas (a mano).** El municipio no publica en datos abiertos el pasaje ni las
  ampliaciones de rutas de 2026, así que [`datos/manual/transporte.json`](datos/manual/transporte.json) se
  edita a mano a partir de comunicados publicados en prensa. Cada aviso tiene fecha `hasta` y deja de mostrarse
  después; `tests/test_manual.py` comprueba que el archivo esté completo antes de publicarlo.
- **Buses (municipio).** Se toma siempre el CSV más reciente del portal. En el CSV de paradas las coordenadas
  vienen mal formateadas (`-2.895.956` en vez de `-2.895956`); Morlaco las corrige y descarta las que caen
  fuera de Cuenca (`metadata.descartadas`). No hay posiciones de buses en tiempo real: no son públicas.
  El recorrido de cada línea sale del shapefile del mismo conjunto (en UTM 17 Sur, convertido a
  latitud y longitud). **El último publicado es de septiembre de 2022**, así que algunas líneas pueden haber
  cambiado; los horarios y frecuencias sí son de 2025. Las líneas 4 y 27 se toman de la
  [IDE del Municipio](https://ide.cuenca.gob.ec/geoserver/ows?service=WFS&request=GetCapabilities) (capas
  `ide:dmt_linea4` y `ide:dmt_linea27`), que coinciden con el recorrido de abril de 2026: la 4 pasa por el Mall
  del Río y el IESS (la del shapefile, por la Feria Libre) y la 27 sube por la Tarqui hasta la Pío Bravo (la del
  shapefile se desvía por la Estévez de Toral). Si la IDE no responde, esas dos líneas se quedan con el trazado
  ya publicado y el resto de buses se actualiza igual.
- **Calles (OpenStreetMap).** Se descargan con la API Overpass todas las vías con nombre de la ciudad, se
  agrupan por nombre y se simplifica su trazado con 4 m de tolerancia. Overpass a veces está saturado o no
  responde a los servidores de GitHub: si el principal (overpass-api.de) falla, se prueba con sus espejos
  públicos en orden (`src/morlaco/sources/overpass.py`), y una respuesta cortada por tiempo no se toma por
  buena. Si todos fallan, se quedan los datos anteriores y basta con volver a correr
  `morlaco update calles`.
- **BiciPública, ciclovías y carga eléctrica (OpenStreetMap).** El portal municipal también las publica, pero sus
  versiones actuales vienen en archivos RAR (que necesitan un programa aparte) y los puntos de carga solo como
  enlace a un mapa externo. OpenStreetMap las tiene en un formato abierto y al día. Su consulta a Overpass
  es pesada y los espejos no la aguantan: si el principal no responde a GitHub, se quedan los
  datos anteriores y la tarea solo lo marca como advertencia durante 7 días (el error dice qué contestó
  cada servidor).
- **Farmacias de turno (ARCSA).** Se leen del PDF mensual de Azuay. La tabla tiene celdas combinadas y textos
  partidos que Morlaco reconstruye, y **errores de la propia fuente**: años mal escritos (que se corrigen),
  farmacias de otros cantones listadas como de Cuenca (se descartan las que nombran otro cantón) y teléfonos
  de otras provincias o de relleno. Por eso conviene **llamar antes de ir**. Las
  direcciones de esquina se ubican con el índice de calles para ordenar por cercanía.
- **Aire (EMOV).** No se guarda en `datos/`: el índice cambia cada hora, así que la app lo pide en vivo a
  la web de la [Red de Monitoreo de la EMOV EP](https://caire.emov.gob.ec/) (una API sin documentar, con CORS
  abierto). Se muestra la estación más cercana que mide partículas, con la hora del dato; si el dato tiene
  más de 4 horas, no aparece. Sin internet se usa la última respuesta, si todavía sirve. Su servidor envía el
  certificado sin el intermedio, así que algunos programas (Python, Node) no lo aceptan aunque los
  navegadores sí. De la misma web sale la temperatura, medida en el Centro Histórico; se muestra si tiene
  menos de dos horas.
- **Cerca de ti (municipio).** WiFi, mercados, pilas y Guardia Ciudadana salen de cuatro CSV del portal Cuenca
  en Datos, cada uno con sus propios errores de coordenadas: `-291,509` por `-2.91509`, UTM con puntos de miles,
  longitudes a las que les falta una cifra. Morlaco recupera lo que puede; los mercados con la longitud rota se
  ubican por su esquina con el índice de calles, y lo que no cae en Cuenca se descarta y se cuenta en
  `metadata.fuentes.<tipo>.descartados`.
- **Cortes de agua (ETAPA y prensa).** ETAPA los anuncia en redes sociales; su web no publica nada desde
  febrero de 2025. El Mercurio sí publica cada aviso. Cada día, `morlaco update agua` busca en su API las
  notas cuyo título anuncia un corte de agua en Cuenca y las guarda en `datos/agua/avisos.json`, con el día
  y el horario del corte cuando la nota los dice. Las que citan a ETAPA **se muestran enseguida, marcadas
  "por confirmar"** y con el enlace a la nota: ETAPA suele anunciar por la tarde un corte para la mañana
  siguiente, y esperar a que alguien lo lea era llegar tarde (pasó el 20 de noviembre de 2026). Por cada nota
  nueva, el workflow abre además un aviso en GitHub (etiqueta `corte-agua`), y GitHub lo manda por correo. Una
  persona lee la nota y, si es un corte de ETAPA, lo copia a
  [`datos/manual/agua.json`](datos/manual/agua.json) con fecha, horario, sectores y fuente, y pasa a mostrarse
  como confirmado; si no, añade el enlace a `descartados` y deja de mostrarse. Un aviso sin revisar se quita
  solo cuando pasa su fecha (o a los dos días, si la nota no dice cuándo es).

## Buses en formato GTFS

[`datos/gtfs/cuenca-buses.zip`](https://nezusas.github.io/morlaco/datos/gtfs/cuenca-buses.zip) es un feed
[GTFS](https://gtfs.org/es/), el formato estándar de horarios que usan las apps de transporte, con las 38 líneas
de bus urbano de Cuenca. Pasa el [validador oficial de MobilityData](https://gtfs-validator.mobilitydata.org/)
sin errores ni avisos, y el workflow lo vuelve a pasar cada día (versión 8.0.1). Además, la revisión diaria hace
sus propias comprobaciones ([`review_gtfs.py`](src/morlaco/review_gtfs.py)): que no falte ningún archivo,
que cada referencia lleve a algo que existe, que las paradas avancen en orden y caigan en Cuenca, y que el
calendario no esté por vencer. Cualquier error o aviso del validador sale en «Datos por revisar».

Cómo está hecho, con lo que publica el municipio:

- **Rutas, sentidos y frecuencias** ("cada 9 min de 05:50 a 21:15"), del CSV de rutas (2025). Es un feed de
  frecuencias (`frequencies.txt`): el municipio no publica horarios exactos por parada.
- **Recorridos** (`shapes.txt`), del shapefile de rutas (septiembre de 2022), salvo las líneas 4 y 27, de la IDE.
- **Paradas**: las terminales de cada recorrido y las paradas registradas por el municipio que quedan a menos
  de 25 m del recorrido, en orden.
- **Tiempos entre paradas**: estimados a 15 km/h de media, porque no hay tiempos de viaje publicados.

No incluye el tranvía, los alimentadores ni los alargues, que no tienen horarios en el CSV. Los nombres de las
empresas vienen del CSV; como `agency_url` se usa la web de la EMOV, que regula el transporte.

Para que estas rutas aparezcan en Google Maps, Google pide que el feed lo envíe el operador o la autoridad de
transporte: este archivo puede servir de base para proponérselo a la EMOV o al municipio.

## Cómo está hecha la web

En [`web/`](web/) está la web, publicada en <https://nezusas.github.io/morlaco/web/>. Es HTML, CSS y
JavaScript sin dependencias que instalar ni paso de compilación.

**La portada** (`index.html`, `css/home.css`, `js/home-page.js`). Las capturas de la app están en
[`web/images/`](web/images/), de día y de noche (`day-today.webp`, `night-today.webp`…), y en inglés en
`web/images/en/` con el mismo nombre: la página elige la de noche si el teléfono está en modo oscuro, y la
carpeta según el idioma. Si la app cambia, hay que rehacer las capturas en los dos idiomas (una prueba avisa
si falta alguna). La portada en inglés (`web/en/index.html`) se hace con `node docs/english-home.mjs` después de
cambiar la de español o sus textos. El dibujo de la ciudad (el Puente Roto, las cúpulas de la Catedral y el Tomebamba) va
dentro del HTML y respeta a quien pide reducir el movimiento.

**Idiomas.** Los textos de la web están en `web/js/texts.js`, en español e inglés. Lo que viene de las
fuentes (nombres de calles, paradas y destinos) se queda como se dice en Cuenca.

**Colores y letra.** Toda la web usa el diseño de la app: carmesí `#c8102e`, amarillo `#f2a900`, rosado
`#fcf0f2` y carbón, con la letra Atkinson Hyperlegible Next (licencia SIL OFL, en
[`web/fonts/`](web/fonts/)), así que la web no pide nada a servidores de terceros. La portada tiene su
hoja (`css/home.css`); datos abiertos y las páginas simples comparten `css/pages.css`. Las dos siguen el modo
claro u oscuro del teléfono.

**La basura por calle.** `basura.html` lee un solo archivo, `web/info/calles.json` (unos 40 KB comprimido), que
`morlaco update` hace con las calles y las zonas: por cada calle, en qué zonas está. Si una calle cruza varias,
pide la calle más cercana y que se confirme.

**Qué se publica.** GitHub Pages publica `web/`, `datos/` e `index.html` (que lleva a la portada);
[`_config.yml`](_config.yml) dice qué se queda fuera.

**Páginas simples.** En [`web/info/`](web/info/) (y en inglés en `web/info/en/`) están el horario de la
basura de cada zona, las farmacias de turno de la semana y los cortes de agua anunciados. Son HTML fijo, sin
que haga falta JavaScript, para que los buscadores las encuentren ("horario de basura zona 4 Cuenca"); cada zona tiene su
imagen para compartir con el horario. Las escribe `morlaco update` con los datos del día, junto con el
mapa del sitio para buscadores ([`sitemap.xml`](sitemap.xml)). Si EMAC cambia el horario de una zona, hay que
rehacer su imagen en `web/info/img/` con [`docs/share-zone.html`](docs/share-zone.html), que dice
cómo (una prueba avisa si falta alguna).

**El cartel.** El [cartel para imprimir](https://nezusas.github.io/morlaco/web/cartel.html) lleva el código
QR de la portada. Se imprime en una hoja A4, en español o en inglés, y si se elige una zona dice también a
qué hora pasa la basura (`cartel.html?zona=4`).

**La tarjeta al compartir.** La imagen que sale en WhatsApp o en redes al compartir la portada, datos
abiertos y las páginas simples es `web/images/share.png`, hecha con `docs/share-home.html` (usa la
captura `day-buses.webp`, que no lleva fecha: si cambia, hay que rehacerla); las de cada zona, las de `web/info/img/`.

**Accesibilidad.** Contraste suficiente en claro y en oscuro, navegación con teclado, títulos en orden para
lectores de pantalla, textos alternativos en las capturas y botones de buen tamaño.

Para verla en tu computadora, sirve la carpeta del proyecto (no solo `web/`, porque datos abiertos y el
cartel leen `datos/`) y abre <http://127.0.0.1:8765/web/>:

```bash
.venv/Scripts/python -m http.server 8765 --bind 127.0.0.1
```

## Uso

Requiere Python 3.10 o superior.

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"     # en Linux o macOS: .venv/bin/python
```

Actualizar todos los datos (escribe en `datos/`):

```bash
.venv/Scripts/python -m morlaco update
```

O solo algunas fuentes: `recoleccion`, `luz`, `buses`, `parroquiales`, `turnos`, `calles`, `movilidad`,
`farmacias`, `tranvia`, `agua`, `cerca`, `feriados`, `parroquias`, `lluvia`.

```bash
.venv/Scripts/python -m morlaco update recoleccion buses
```

Si una fuente falla, las demás se actualizan igual, el comando termina con código 1 y el error queda en
`datos/estado.json` junto con la fecha de la última actualización buena. Los archivos de datos no llevan la
fecha de generación, así que solo cambian cuando cambia la fuente.

### Actualización automática

El workflow [`update-data.yml`](.github/workflows/update-data.yml) lo hace solo en GitHub:

- **Todos los días de madrugada** (03:17 de Cuenca) revisa las fuentes que cambian seguido: `recoleccion`, `luz`,
  `farmacias`, `tranvia` y `agua`.
- **Cada dos horas de día** otro workflow ([`press.yml`](.github/workflows/press.yml)) busca avisos en la prensa y,
  si la última copia pasa de 5 horas, lee el pronóstico de lluvia (`lluvia`).
- **Los lunes a las 03:47** revisa todas y publica aunque no haya cambios, para que conste la revisión.
- Las horas no caen en punto a propósito: GitHub retrasa las tareas programadas, y a las horas en punto es
  cuando más (con las 06:00 en punto arrancaba entre seis y diez horas tarde).
- Antes de publicar pasa todas las pruebas con los datos nuevos. Si alguna falla, no publica nada.
- Con los datos nuevos rehace las páginas simples de `web/info/` y el mapa del sitio.
- Publica en `main` solo si algún archivo de datos cambió o si una fuente empezó a fallar o se recuperó. Eso lo
  decide `morlaco changes`.
- Si una fuente falla, publica el resto y la ejecución queda en rojo, así que GitHub avisa por correo.
- Si la prensa anuncia un corte de agua nuevo, abre un aviso en GitHub (etiqueta `corte-agua`) para que una
  persona lo revise; GitHub también lo manda por correo.
- **Revisa lo que se queda viejo** con `morlaco review` y lo pone en un único aviso, "Datos por revisar"
  (etiqueta `revisar-datos`), que se actualiza cada día y se cierra solo cuando todo está al día:
  - las farmacias de turno publicadas se acaban en menos de 7 días;
  - un cambio de línea o el aviso de feriados vence en menos de 14 días;
  - el pasaje o los feriados llevan más de 90 días sin revisarse;
  - una fuente sigue fallando;
  - la prensa anuncia un día de descanso por decreto que aún no está en la lista;
  - el feed GTFS tiene un problema, el validador oficial da un error o un aviso, o el calendario vence en
    menos de 60 días.
- También se puede lanzar a mano desde la pestaña *Actions*, con todas las fuentes o solo algunas.

## Desarrollo

```bash
.venv/Scripts/python -m pytest
.venv/Scripts/python -m ruff check .
.venv/Scripts/python -m ruff format --check .
node --test "tests/web/*.test.mjs"
```

Las pruebas no usan la red: el parseo de cada fuente son funciones puras que se prueban con ejemplos (el PDF
de Centro Sur de `tests/fixtures` es uno real). En la web pasa lo mismo: `web/js/texts.js` no
toca la página ni la red, y sus pruebas corren con Node 20 o superior. Las de la portada revisan, además,
que cada archivo que pide exista y que cada captura esté de día, de noche y en los dos idiomas.

La app tiene su propio repositorio, privado. Para compilarla se clona dentro de esta carpeta como `android/`
(este repositorio la ignora), porque al compilar copia los archivos de `datos/`.

```
specs/                qué debe hacer cada parte y qué prueba lo comprueba
src/morlaco/
  cli.py              los comandos "morlaco update", "changes", "water-notices" y "review"
  updater.py          corre las fuentes, escribe sus archivos y anota en estado.json cómo le fue a cada una
  changes.py          decide si hay algo que publicar tras actualizar
  catalog.py          el catálogo de los datos (datos/indice.json) y su política de estabilidad
  calendars.py        calendarios .ics: basura por zona, cortes de agua y feriados
  pages.py            las páginas simples para buscadores (web/info/) y el mapa del sitio
  street_zones.py     por qué zonas de basura pasa cada calle (web/info/calles.json)
  page_language.py    los textos de esas páginas, en español e inglés
  review_report.py    lo que se queda viejo: farmacias que se acaban, avisos que vencen, fuentes que fallan
  pharmacy_watch.py   vigila los cambios de farmacias en OpenStreetMap antes de publicarlos
  gtfs.py             feed GTFS de los buses (rutas, frecuencias, paradas y recorridos)
  review_gtfs.py      comprobaciones propias del feed GTFS
  network.py          descargas HTTP con reintentos (lo único que toca la red)
  output.py           lectura y escritura de JSON, GeoJSON y texto
  common.py           texto, horas, días y meses
  geo.py              conversión de UTM a latitud y longitud
  sources/
    base.py           lo que cumple toda fuente (la clase Source)
    registry.py       la lista de todas las fuentes
    emac.py           zonas de recolección (KML)
    centrosur.py      suspensiones de luz (PDF) y cronogramas sueltos (API de WordPress)
    buses.py          rutas, recorridos y paradas (API CKAN del portal municipal)
    duties.py         primer y último bus de cada línea (PDF del Consorcio SIR)
    rural_buses.py    líneas a las parroquias, con sus paradas (PDF del Consorcio SIR)
    route_shapes.py   recorrido de las líneas (shapefile del municipio)
    mobility.py       BiciPública, ciclovías y carga eléctrica (API Overpass)
    pharmacies.py     farmacias de turno (PDF mensual de ARCSA)
    el_mercurio.py    búsqueda de notas de prensa (API de El Mercurio)
    water.py          avisos de cortes de agua en la prensa, por confirmar
    holidays.py       avisos de días de descanso en la prensa, por revisar
    press.py          avisos de cierres de vías y cortes de luz en la prensa, sin revisar
    rain.py           lluvia por horas (Open-Meteo)
    nearby.py         WiFi, mercados, pilas y Guardia Ciudadana (CSV del portal Cuenca en Datos)
    tram.py           estaciones del tranvía (API de su web)
    streets.py        índice de calles (API Overpass de OpenStreetMap)
    parishes.py       contornos de las parroquias (API Overpass)
    overpass.py       consultas a Overpass con servidores de respaldo
    pdf.py            lectura de los PDF
web/
  index.html          la portada: invita a usar la app Cuenca Hoy
  basura.html         los días de la basura por calle
  en/                 la portada en inglés (la escribe docs/english-home.mjs)
  datos.html          la página "Datos abiertos", hecha a partir del catálogo
  cartel.html         el cartel con código QR para imprimir
  js/                 lo que hace cada página y los textos en español e inglés (texts.js)
  css/                el estilo de la portada (home.css) y el de las demás páginas (pages.css)
  images/             capturas de la app (de día y de noche), ícono e imagen para compartir
  fonts/              Atkinson Hyperlegible, con su licencia
  info/               páginas simples para buscadores (las escribe pages.py)
tests/                pruebas de Python (pytest)
tests/web/            pruebas de la web (node --test)
docs/
  sources.md          dónde está cada dato y qué tan al día está
  share-zone.html     de dónde salen las imágenes para compartir el horario de cada zona
  english-home.mjs    hace la portada en inglés
  share-home.html     de dónde sale la imagen para compartir la portada (web/images/share.png)
```

Antes de programar se escribe qué debe hacer el cambio en [`specs/`](specs/): primero el requisito, después la
prueba y al final el código, que va en inglés.

Para añadir una fuente: escribe su especificación, crea en `sources/` una clase que herede de `Source`, añádela
a `registry.py` y escribe sus pruebas.

## Próximos pasos

- Días de recolección de cada parroquia rural. EMAC solo publica la regla general, que la app ya muestra;
  se los pedimos el 19 de noviembre de 2026 con una solicitud de acceso a la información pública.
- Tomar más trazados de la IDE del Municipio cuando confirme las condiciones de uso de sus capas (hoy solo
  se usan las líneas 4 y 27).

## Quién lo hace

Morlaco lo hace y lo mantiene [Nezu S.A.S.](https://www.nezuecuador.com/), una empresa de Cuenca, como aporte a
la ciudad: los datos y el código que los prepara y publica (este repositorio) son abiertos y cualquiera
puede usarlos. La app Cuenca Hoy es gratuita. No es un servicio oficial ni tiene
relación con las instituciones que publican los datos. Para escribirnos: <nezu.ec@nezuecuador.com>.

## Colaborar

Puedes ayudar sin programar: [avisa si no encuentra tu esquina](https://github.com/NezuSas/morlaco/issues/new?template=direccion.yml),
[si un dato está mal](https://github.com/NezuSas/morlaco/issues/new?template=dato.yml) o
[propón una idea](https://github.com/NezuSas/morlaco/issues/new?template=idea.yml). Si programas, la
[guía para colaborar](CONTRIBUTING.md) explica cómo preparar el proyecto y tiene tareas para empezar.

Las universidades de Cuenca piden horas de vinculación con la sociedad: Morlaco es un buen lugar para hacerlas.

## Licencia de los datos

El código es software libre bajo la [licencia MIT](LICENSE).

Los datos mantienen la licencia de su fuente. Los conjuntos del portal Cuenca en Datos (rutas, recorridos,
paradas y el mapa de zonas de recolección) están publicados bajo **Creative Commons No Comercial**: se
pueden usar y compartir citando la fuente, pero no con fines comerciales. Los PDF de Centro Sur son
información pública de su web.

Lo que Morlaco recopila a mano (`datos/manual/`: pasaje, cambios de líneas, cortes de agua, feriados) se
publica bajo [Creative Commons Atribución 4.0](https://creativecommons.org/licenses/by/4.0/deed.es): se puede
usar para cualquier fin citando «Morlaco».

El índice de calles (`datos/calles/`) es una base de datos derivada de OpenStreetMap y se distribuye bajo la
[Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/): © colaboradores de
OpenStreetMap. Quien lo reutilice debe citar a OpenStreetMap y compartir sus mejoras bajo la misma licencia.
