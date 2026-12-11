# Páginas simples y catálogo

Las páginas de `web/info/`, para quien llega desde un buscador, y el catálogo de los datos abiertos (`datos/indice.json`).

## Páginas

| Código | Requisito | Prueba |
|---|---|---|
| PAG-01 | Hay una página por zona de basura, en español y en inglés, con sus días y su horario; cada una enlaza a su versión en el otro idioma | `test_pages.py::test_zone_pages_in_both_languages` |
| PAG-02 | La página de farmacias muestra el turno de hoy y el siguiente; si no hay turno publicado, lo dice. El turno cambia a las 6 de la mañana: ese día salen el que termina y el que empieza, y la página quita sola el que ya terminó | `test_pages.py::test_pharmacies_on_duty_today_and_the_next_shift`, `test_the_day_the_shift_changes_both_are_shown` |
| PAG-03 | La página de agua muestra solo los cortes de hoy en adelante; si no hay, lo dice | `test_pages.py::test_only_the_water_cuts_to_come` |
| PAG-04 | Los cortes que nadie ha revisado salen aparte, «por confirmar» y con el enlace a la nota, hasta que pasa su fecha | `test_pages.py::test_unconfirmed_water_cuts_are_shown_as_such` |
| PAG-05 | El mapa del sitio lleva la portada, los datos abiertos y todas las páginas, y se escribe junto a `web/` | `test_pages.py::test_sitemap`, `test_writing_leaves_the_sitemap_next_to_web` |
| PAG-150 | `web/info/calles.json` dice por qué zonas de basura pasa cada calle. Si va por el borde de dos, cuentan las dos; si pasa por varias, trae las calles que la cruzan en cada una; lo que no está en ninguna sale como 0 | `test_street_zones.py` |
| PAG-151 | Cada zona ofrece suscribirse a su calendario (en el iPhone o en Google Calendar), no solo bajarlo | `test_pages.py::test_a_zone_offers_to_subscribe_to_its_calendar` |
| PAG-152 | Las páginas llevan el nombre «Cuenca Hoy» en la pestaña y dicen el tamaño verdadero de su imagen para compartir | `test_pages.py::test_pages_carry_the_name_of_the_app_and_the_size_of_their_image` |
| PAG-06 | Cada zona tiene su imagen para compartir en los dos idiomas | `test_pages.py::test_every_zone_has_its_share_image` |

## Catálogo

| Código | Requisito | Prueba |
|---|---|---|
| CAT-01 | Cada conjunto de datos tiene título, descripción, formato, frecuencia, fuente y licencia, y no se repite | `test_catalog.py::test_every_dataset_is_complete` |
| CAT-02 | Cada conjunto tiene su versión en inglés, con los mismos campos | `test_catalog.py::test_every_dataset_has_its_english_version` |
| CAT-03 | Los archivos que describe existen | `test_catalog.py::test_the_files_of_the_catalogue_exist` |
| CAT-04 | Todo archivo que escribe una fuente está descrito | `test_catalog.py::test_everything_the_cli_writes_is_in_the_catalogue` |
| CAT-05 | `datos/indice.json` es igual al catálogo del código | `test_catalog.py::test_the_published_index_is_up_to_date` |
