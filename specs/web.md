# Web: portada, basura por calle, datos abiertos y cartel

Cuatro páginas sin servidor que invitan a la app, dicen los días de la basura, muestran los datos y se imprimen. El código está en
`web/js/` (una clase por archivo) y el estilo en `web/css/`.

| Código | Requisito | Prueba |
|---|---|---|
| WEB-1 | Todo texto existe en español y en inglés, y no sobra ninguno. | `texts.test.mjs`: both languages have the same keys; no text is left that no page uses |
| WEB-2 | El idioma es el que pide la dirección; si no, el guardado; si no, el del navegador; si no, español. | `language-preference.test.mjs` |
| WEB-3 | Sin almacenamiento (modo privado) las páginas funcionan igual. | `language-preference.test.mjs`: without storage it still works |
| WEB-4 | Cada captura de la app tiene versión de día, de noche, en español y en inglés. | `home.test.mjs`: every screenshot of the app… |
| WEB-5 | Las páginas solo piden archivos que existen. | `home.test.mjs`: … only ask for files that exist |
| WEB-6 | La portada no carga mapas ni instala nada en el navegador. | `home.test.mjs`: the home page invites to the app |
| WEB-7 | Cada archivo del catálogo dice cuándo se actualizó, en hora de Cuenca, y si su fuente falló. | `open-data.test.mjs` |
| WEB-8 | Si un archivo de datos no se puede leer, la página sigue: sin catálogo lo dice, y el cartel sale sin horario. | `open-data.test.mjs`: a file that cannot be read is null |
| WEB-150 | Se escribe la calle como se habla (sin tildes, con «av.», con número de casa, como esquina) y salen las que coinciden. | `street-finder.test.mjs` |
| WEB-151 | Si la calle cruza varias zonas, la página pide confirmar, deja elegir la calle más cercana y muestra los días de cada zona. Lo escrito no sale del teléfono. | Sin prueba |
| WEB-152 | La portada en inglés tiene su propia dirección (`web/en/`), hecha desde la de español, y cada una dice cuál es la otra. | `home.test.mjs`: the English home page is up to date |
| WEB-153 | La portada lleva arriba a lo que ya se puede ver: basura, farmacias de turno y cortes de agua. | `home.test.mjs`: the home page leads to what can be seen today |
| WEB-154 | No se publican los papeles de trabajo, pero sí todo lo de `web/` y `datos/`; la dirección principal lleva a la portada. | `test_website.py` |
| WEB-155 | No se publica una página con espacios por llenar. | `test_website.py::test_no_unfinished_page_is_published` |

## Quién hace qué

| Clase | Su única tarea |
|---|---|
| `Translator` | Dar el texto en el idioma elegido. |
| `LanguagePreference` | Recordar el idioma. |
| `TranslatedPage` | Base de las páginas: llena los textos y maneja el botón de idioma. |
| `HomePage`, `GarbagePage`, `OpenDataPage`, `PosterPage` | Lo propio de cada página. |
| `StreetFinder` | Encontrar una calle por lo que se escribe. |
| `OpenData` | Leer los archivos públicos. |
| `DatasetCard` | Dibujar un archivo del catálogo. |
| `AppSharer` | Compartir la app. |
