import assert from "node:assert/strict";
import { test } from "node:test";

import { StreetFinder } from "../../web/js/street-finder.js";

const finder = new StreetFinder(
  ["Avenida Loja", "Avenida Remigio Crespo Toral", "Calle del Retorno", "12 de Abril", "Mariscal Sucre", "Simón Bolívar", "Avenida Simón Bolívar", "José Ortega y Gasset"].map((n) => ({ n, z: [1], o: n === "Mariscal Sucre" ? ["Sucre"] : undefined })),
);
const first = (typed) => finder.find(typed)[0]?.n;

test("a street is found the way people write it", () => {
  assert.equal(first("loja"), "Avenida Loja");
  assert.equal(first("Av. Loja"), "Avenida Loja");
  assert.equal(first("REMIGIO CRESPO 5-43"), "Avenida Remigio Crespo Toral");
  assert.equal(first("12 de abr"), "12 de Abril");
  assert.equal(first("calle sucre"), "Mariscal Sucre");
});

test("at a corner, the first street answers", () => {
  assert.equal(first("Loja y 12 de Abril"), "Avenida Loja");
  assert.equal(first("Loja, 12 de Abril"), "Avenida Loja");
  assert.equal(first("Ortega y Gasset"), "José Ortega y Gasset");
});

test("every street with that name comes out", () => {
  assert.deepEqual(finder.find("simon bolivar").map((street) => street.n), ["Avenida Simón Bolívar", "Simón Bolívar"]);
});

test("what is not a street finds nothing", () => {
  assert.deepEqual(finder.find("xyz"), []);
  assert.deepEqual(finder.find("  "), []);
  assert.deepEqual(finder.find("av."), []);
});
