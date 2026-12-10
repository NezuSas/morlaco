# Web: portada, datos abiertos y cartel

Tres páginas sin servidor que invitan a la app, muestran los datos y se imprimen. El código está en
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

## Quién hace qué

| Clase | Su única tarea |
|---|---|
| `Translator` | Dar el texto en el idioma elegido. |
| `LanguagePreference` | Recordar el idioma. |
| `TranslatedPage` | Base de las páginas: llena los textos y maneja el botón de idioma. |
| `HomePage`, `OpenDataPage`, `PosterPage` | Lo propio de cada página. |
| `OpenData` | Leer los archivos públicos. |
| `DatasetCard` | Dibujar un archivo del catálogo. |
| `AppSharer` | Compartir la app. |
