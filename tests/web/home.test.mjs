import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { test } from "node:test";

import { englishHome } from "../../docs/english-home.mjs";
import { PAGES, read, scripts, SITE } from "./site.mjs";

const html = read("index.html");

for (const page of PAGES) {
  test(`${page} only asks for files that exist`, () => {
    const paths = [...read(page).matchAll(/(?:(?:src|href|srcset)="|from ")([^"#]+)"/g)]
      .map((match) => match[1])
      .filter((path) => !/^(https?:|mailto:|\.\/$)/.test(path));
    assert.ok(paths.length >= 3, `only ${paths.length} paths`);
    for (const path of paths) assert.ok(existsSync(new URL(path, SITE)), `${path} does not exist`);
  });
}

test("the styles and scripts only ask for files that exist", () => {
  for (const sheet of ["css/home.css", "css/pages.css"])
    for (const [, path] of read(sheet).matchAll(/url\("([^"]+)"\)/g)) assert.ok(existsSync(new URL(path, new URL(sheet, SITE))), path);
  for (const { name, source } of scripts())
    for (const [, path] of source.matchAll(/from "([^"]+)"/g)) assert.ok(existsSync(new URL(path, new URL("js/", SITE))), `${name}: ${path}`);
});

test("the home page invites to the app: no map, no manifest and no service worker", () => {
  assert.doesNotMatch(html, /maplibre|leaflet/i);
  assert.doesNotMatch(html, /rel="manifest"/);
  for (const { source } of scripts()) assert.doesNotMatch(source, /serviceWorker/);
  assert.match(html, /data-t="homeComingSoon"/);
});

test("every screenshot of the app has a day and a night version", () => {
  const screenshots = [...html.matchAll(/images\/day-([\w-]+)\.webp/g)].map((match) => match[1]);
  assert.ok(screenshots.length >= 5);
  for (const name of screenshots) assert.ok(html.includes(`images/night-${name}.webp`), name);
});

test("every screenshot of the app is also in English, day and night", () => {
  const files = [...html.matchAll(/images\/((?:day|night)-[\w-]+\.webp)/g)].map((match) => match[1]);
  assert.ok(files.length >= 10);
  for (const file of files) assert.ok(existsSync(new URL(`images/en/${file}`, SITE)), `missing images/en/${file}`);
});

test("the home page leads to what can be seen today, before the invitation to the app", () => {
  for (const path of ["basura.html", "info/farmacias-de-turno.html", "info/cortes-de-agua.html"]) {
    const position = html.indexOf(`href="${path}"`);
    assert.ok(position > 0 && position < html.indexOf("homeComingSoon"), path);
  }
});

test("the English home page is up to date (node docs/english-home.mjs)", () => {
  assert.equal(read("en/index.html"), englishHome());
  for (const home of [html, englishHome()])
    for (const language of ["es", "en"]) assert.match(home, new RegExp(`rel="alternate" hreflang="${language}"`));
});
