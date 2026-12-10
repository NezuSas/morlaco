import assert from "node:assert/strict";
import { test } from "node:test";

import { DatasetCard } from "../../web/js/dataset-card.js";
import { OpenData } from "../../web/js/open-data.js";
import { Translator } from "../../web/js/translator.js";

const answer = (value) => async () => ({ ok: true, json: async () => value });
const status = { emac: { actualizado: "2026-12-01T12:37:00Z", ok: true }, agua: { actualizado: "2026-12-01T12:37:00Z", ok: false } };

test("the zones come in order", async () => {
  const features = [{ properties: { zona: 3 } }, { properties: { zona: 1 } }];
  assert.deepEqual((await new OpenData(answer({ features })).zones()).map((zone) => zone.zona), [1, 3]);
});

test("a file that cannot be read is null, and the zones are empty", async () => {
  const offline = new OpenData(async () => { throw new Error("offline"); });
  assert.equal(await offline.catalog(), null);
  assert.deepEqual(await offline.zones(), []);
  assert.equal(await new OpenData(async () => ({ ok: false })).status(), null);
});

test("a dataset says when it was updated, in Cuenca time", () => {
  const card = new DatasetCard(new Translator(), status);
  assert.match(card.updated({ fuente_morlaco: "emac" }), /^Actualizado el 1 de diciembre de 2026.*7:37.*[^.]\.$/);
});

test("a dataset whose source failed says so", () => {
  const translator = new Translator("en");
  const text = new DatasetCard(translator, status).updated({ fuente_morlaco: "agua" });
  assert.ok(text.endsWith(translator.text("dataFailed")), text);
});

test("a dataset kept by hand says so, and one without news says nothing", () => {
  const translator = new Translator();
  const card = new DatasetCard(translator, null);
  assert.equal(card.updated({ frecuencia: "a mano" }), translator.text("dataManual"));
  assert.equal(card.updated({ fuente_morlaco: "emac" }), null);
});
