import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { afterEach, test } from "node:test";

import { t, usarIdioma } from "../../web/textos.js";

const web = new URL("../../web/", import.meta.url);
const html = readFileSync(new URL("index.html", web), "utf8");

afterEach(() => usarIdioma("es"));

test("la portada solo pide archivos que existen", () => {
  const rutas = [...html.matchAll(/(?:src|href|srcset)="([^"#]+)"/g)]
    .map((m) => m[1])
    .filter((r) => !/^(https?:|mailto:|\.\/$)/.test(r));
  assert.ok(rutas.length > 10, `solo ${rutas.length} rutas`);
  for (const ruta of rutas) assert.ok(existsSync(new URL(ruta, web)), `no existe ${ruta}`);
});

test("la portada invita a la app: sin mapa, sin manifiesto y sin service worker propio", () => {
  assert.doesNotMatch(html, /maplibre|leaflet/i);
  assert.doesNotMatch(html, /rel="manifest"/);
  assert.doesNotMatch(readFileSync(new URL("portada.js", web), "utf8"), /serviceWorker/);
  assert.match(html, /data-t="ptMuyPronto"/);
});

test("el service worker de la web vieja borra su copia y se da de baja", () => {
  const sw = readFileSync(new URL("sw.js", web), "utf8");
  assert.match(sw, /caches\.delete/);
  assert.match(sw, /registration\.unregister\(\)/);
  assert.doesNotMatch(sw, /addEventListener\("fetch"/);
});

test("los textos alternativos y los de portada.js existen en los dos idiomas", () => {
  const claves = [
    ...[...html.matchAll(/data-t-alt="(\w+)"/g)].map((m) => m[1]),
    ...[...readFileSync(new URL("portada.js", web), "utf8").matchAll(/\bt\("(\w+)"\)/g)].map((m) => m[1]),
  ];
  assert.ok(claves.length >= 6);
  for (const idioma of ["es", "en"]) {
    usarIdioma(idioma);
    for (const clave of claves) assert.doesNotThrow(() => t(clave), `falta ${idioma}:${clave}`);
  }
});

test("cada captura de la app tiene su versión de día y de noche", () => {
  const capturas = [...html.matchAll(/portada\/dia-([\w-]+)\.webp/g)].map((m) => m[1]);
  assert.ok(capturas.length >= 5);
  for (const nombre of capturas) assert.match(html, new RegExp(`portada/noche-${nombre}\.webp`), nombre);
});

test("cada captura de la app está también en inglés, de día y de noche", () => {
  const capturas = [...html.matchAll(/portada\/((?:dia|noche)-[\w-]+\.webp)/g)].map((m) => m[1]);
  assert.ok(capturas.length >= 10);
  for (const archivo of capturas) assert.ok(existsSync(new URL(`portada/en/${archivo}`, web)), `falta portada/en/${archivo}`);
});
