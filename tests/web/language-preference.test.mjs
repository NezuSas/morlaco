import assert from "node:assert/strict";
import { test } from "node:test";

import { LanguagePreference } from "../../web/js/language-preference.js";

const storage = (saved = {}) => ({ getItem: (key) => saved[key] ?? null, setItem: (key, value) => (saved[key] = value) });
const preference = (saved, browser) => new LanguagePreference(() => storage({ "morlaco:idioma": saved }), browser);

test("the saved language wins; else the browser's; Spanish by default", () => {
  assert.equal(preference("en", ["es-EC"]).initial(), "en");
  assert.equal(preference(null, ["en-US", "es"]).initial(), "en");
  assert.equal(preference(null, ["fr-FR", "es-EC"]).initial(), "es");
  assert.equal(preference("xx", ["de-DE"]).initial(), "es");
  assert.equal(preference(undefined, "en-GB").initial(), "en");
});

test("the language the address asks for wins over the saved one", () => {
  assert.equal(preference("es", ["es-EC"]).initial("en"), "en");
});

test("save remembers it for the next visit", () => {
  const device = storage();
  new LanguagePreference(() => device).save("en");
  assert.equal(new LanguagePreference(() => device, ["es-EC"]).initial(), "en");
});

test("without storage it still works", () => {
  const blocked = new LanguagePreference(() => { throw new Error("blocked"); }, ["en-US"]);
  assert.equal(blocked.initial(), "en");
  assert.doesNotThrow(() => blocked.save("es"));
});
