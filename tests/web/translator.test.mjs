import assert from "node:assert/strict";
import { test } from "node:test";

import { Translator } from "../../web/js/translator.js";

test("an unknown language falls back to Spanish", () => {
  assert.equal(new Translator("fr").language, "es");
});

test("it knows the other language and the locale", () => {
  const translator = new Translator();
  assert.deepEqual([translator.otherLanguage, translator.locale], ["en", "es-EC"]);
  translator.use("en");
  assert.deepEqual([translator.otherLanguage, translator.locale], ["es", "en"]);
});

test("text fills variables, runs functions and rejects missing keys", () => {
  const spanish = new Translator();
  assert.equal(spanish.text("posterZone", { zone: 4 }), "Zona 4");
  assert.equal(spanish.text("dataFields", { count: 3 }), "Campos principales (3)");
  assert.equal(new Translator("en").text("posterZone", { zone: 4 }), "Zone 4");
  assert.throws(() => spanish.text("doesNotExist"));
});

test("missingKeys says what each language lacks", () => {
  const translator = new Translator("es", { es: { a: "A", b: "B" }, en: { a: "A" } });
  assert.deepEqual(translator.missingKeys(), ["en:b"]);
});

test("list joins with y / and", () => {
  assert.equal(new Translator().list(["lunes", "miércoles", "viernes"]), "lunes, miércoles y viernes");
  const english = new Translator("en");
  assert.equal(english.list(["Monday", "Friday"]), "Monday and Friday");
  assert.equal(english.list(["Monday"]), "Monday");
});

test("weekdays and times in both languages", () => {
  const spanish = new Translator();
  assert.equal(spanish.weekday(1), "lunes");
  assert.equal(spanish.time("24:00"), "medianoche");
  assert.equal(spanish.time("20:00"), "20:00");
  const english = new Translator("en");
  assert.equal(english.weekday(3), "Wednesday");
  assert.equal(english.time("00:00"), "midnight");
});
