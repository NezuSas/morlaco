# Cómo colaborar con Morlaco

Morlaco es de y para la gente de Cuenca. Puedes ayudar aunque no sepas programar.

## Sin programar

- **¿No encuentra tu esquina?** Abre un reporte con la plantilla
  [No encuentra mi dirección](https://github.com/NezuSas/morlaco/issues/new?template=direccion.yml).
  Cada caso real mejora la búsqueda para todos.
- **¿Un horario o una parada no coincide con lo que ves en tu calle?** Usa
  [Un dato está mal](https://github.com/NezuSas/morlaco/issues/new?template=dato.yml).
- **¿Ves en la prensa o en redes un corte de agua, un cambio de ruta o un nuevo pasaje?** Avísanos con el
  enlace: lo revisamos y lo añadimos con su fuente.
- **¿Se te ocurre algo útil para la ciudad?** Cuéntalo en
  [Una idea para Morlaco](https://github.com/NezuSas/morlaco/issues/new?template=idea.yml), y si sabes dónde se
  publican esos datos, mejor.
- **Comparte la app Cuenca Hoy** con tu familia, tu barrio o tu grupo de WhatsApp:
  <https://nezusas.github.io/morlaco/web/>.

Para abrir un reporte necesitas una cuenta de GitHub (es gratis). Si no tienes, escribe a
<nezu.ec@nezuecuador.com>. No escribas
datos personales: con la esquina basta.

## Programando

### Preparar el proyecto

Necesitas Python 3.10 o superior y Node 20 o superior.

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"     # en Linux o macOS: .venv/bin/python
```

### Antes de enviar un cambio

```bash
.venv/Scripts/python -m pytest
.venv/Scripts/python -m ruff check .
.venv/Scripts/python -m ruff format --check .
node --test "tests/web/*.test.mjs"
```

Para ver la página en tu computadora, sirve la carpeta del proyecto y abre <http://127.0.0.1:8765/web/>:

```bash
.venv/Scripts/python -m http.server 8765 --bind 127.0.0.1
```

### Cómo está hecho

- `specs/` dice qué debe hacer cada parte y qué prueba lo comprueba. Empieza por ahí: primero el requisito,
  después la prueba y al final el código. [`specs/README.md`](specs/README.md) tiene las reglas.
- `src/morlaco/sources/` tiene una clase por fuente pública, que hereda de `Source` y separa la descarga de la
  lectura, hecha con funciones puras probadas con ejemplos.
- `web/` es la portada que invita a la app, más la basura por calle, datos abiertos y el cartel: HTML, CSS y JavaScript sin compilación. Los textos, sin DOM (`web/js/texts.js`), tienen
  pruebas en `tests/web/`.
- `datos/` lo genera `morlaco update`; no se edita a mano, salvo `datos/manual/`, que guarda lo que no
  está en datos abiertos (pasaje, cambios de líneas, cortes de agua, feriados), cada dato con su fuente.
- `docs/sources.md` dice dónde está hoy cada dato de Cuenca. Si encuentras una fuente mejor, añádela ahí.

### Buenas primeras tareas

- **Revisar o mejorar las traducciones** de `web/js/texts.js` (español e inglés), o añadir otro idioma: cada texto
  tiene su clave y las pruebas avisan si falta alguna.
- **Mejorar OpenStreetMap en Cuenca**: si falta una ciclovía, una estación de BiciPública o un punto de carga,
  añádelo en [openstreetmap.org](https://www.openstreetmap.org) y Morlaco lo recogerá en la siguiente
  actualización.
- **Revisar las farmacias de turno de tu barrio**: si una dirección o un teléfono está mal en la app, avisa;
  si el error viene del PDF de ARCSA, también conviene reportárselo a ARCSA.

### Estilo

- Textos de la interfaz en español claro, de usted y sin tecnicismos ("Saque la bolsa negra", no
  "Depositar residuos").
- El código, en inglés: nombres, comentarios y pruebas. Los datos, las páginas y los documentos, en español.
- Clases con una sola tarea, que reciben lo que necesitan (la red, el reloj, el disco) por su constructor.
- Cada cambio, con sus pruebas.

## Licencias

El código es MIT. Al enviar un cambio aceptas publicarlo bajo esa licencia. Los datos conservan la licencia de su
fuente (ver el [README](README.md#licencia-de-los-datos)).
