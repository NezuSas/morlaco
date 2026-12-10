import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { TEXTS } from "../../web/js/texts.js";
import { Translator } from "../../web/js/translator.js";
import { PAGES, read, scripts } from "./site.mjs";

const usedKeys = (html) => [...html.matchAll(/data-t(?:-[a-z-]+)?="(\w+)"/g)].map((match) => match[1]);

test("both languages have the same keys", () => {
  assert.deepEqual(new Translator().missingKeys(), []);
});

for (const page of PAGES) {
  test(`every key used by ${page} exists`, () => {
    const keys = usedKeys(read(page));
    assert.ok(keys.length > 8, `only ${keys.length} marked texts`);
    for (const language of ["es", "en"]) {
      const translator = new Translator(language);
      for (const key of keys) assert.doesNotThrow(() => translator.text(key), `missing ${language}:${key}`);
    }
  });
}

test("every key used by the scripts exists", () => {
  const keys = scripts().flatMap(({ source }) => [...source.matchAll(/\btext\(\s*"(\w+)"/g)].map((match) => match[1]));
  assert.ok(keys.length >= 10, `only ${keys.length} keys`);
  for (const key of keys) assert.ok(key in TEXTS.es, `missing ${key}`);
});

test("the open data page leaves no visible text untranslated", () => {
  const html = read("datos.html");
  const body = html.slice(html.indexOf("<body"), html.indexOf("<script"));
  // Every paragraph, title, term or list item carries its text key (except code).
  const unmarked = [...body.matchAll(/<(h1|h2|p|dt|li)\b(?![^>]*data-t)[^>]*>([^<]*[a-záéíóúñ][^<]*)</gi)]
    .map((match) => match[2].trim())
    .filter((text) => text && text !== "Morlaco");
  assert.deepEqual(unmarked, []);
});

test("no text is left that no page uses", () => {
  const marked = PAGES.map(read).flatMap(usedKeys);
  const everything = scripts().filter(({ name }) => name !== "texts.js").map(({ source }) => source).join("\n");
  const used = new Set([...marked, ...[...everything.matchAll(/"(\w+)"/g)].map((match) => match[1])]);
  const keys = Object.keys(TEXTS.es);
  assert.ok(keys.length > 100, `only ${keys.length} keys`);
  assert.deepEqual(keys.filter((key) => !used.has(key)), []);
});
