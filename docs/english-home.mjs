// Makes the home page in English (web/en/index.html) from the Spanish one and web/js/texts.js,
// so that search engines can read it. After changing either of them: node docs/english-home.mjs

import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

import { TEXTS } from "../web/js/texts.js";

const WEB = new URL("../web/", import.meta.url);
const ADDRESS = "https://nezusas.github.io/morlaco/web/";

const escaped = (text) => text.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll('"', "&quot;");

/** The tag with an attribute changed. */
const withAttribute = (tag, name, value) => tag.replace(new RegExp(`\\s${name}="[^"]*"`), (found) => `${found[0]}${name}="${escaped(value)}"`);

export function englishHome() {
  const texts = TEXTS.en;
  const meta = { description: texts.homeLead, "og:title": texts.homeTitle, "og:description": texts.homeLead, "og:locale": "en_US", "og:url": `${ADDRESS}en/`, "og:image:alt": texts.homeBusesAlt };
  return readFileSync(new URL("index.html", WEB), "utf8")
    .replace('<html lang="es-EC">', '<html lang="en" data-language="en">')
    .replace('<meta charset="utf-8" />', '<meta charset="utf-8" />\n    <base href="../" />')
    .replace(/<title>[^<]*/, `<title>${escaped(texts.homePageTitle)}`)
    .replace(/<meta\s[^>]*>/g, (tag) => {
      const key = tag.match(/(?:name|property)="([^"]+)"/)?.[1];
      return key in meta ? withAttribute(tag, "content", meta[key]) : tag;
    })
    .replace(`rel="canonical" href="${ADDRESS}"`, `rel="canonical" href="${ADDRESS}en/"`)
    .replace('href="#content"', 'href="en/#content"')
    .replace('class="brand" href="./"', 'class="brand" href="en/"')
    .replace('class="language" lang="en"', 'class="language" lang="es"')
    .replace(/"images\/((?:day|night)-)/g, '"images/en/$1')
    .replace(/(data-t="(\w+)"[^>]*>)[^<]*/g, (_, opening, key) => opening + escaped(texts[key]))
    .replace(/<[^>]*\sdata-t-alt="(\w+)"[^>]*>/g, (tag, key) => withAttribute(tag, "alt", texts[key]))
    .replace(/<[^>]*\sdata-t-aria-label="(\w+)"[^>]*>/g, (tag, key) => withAttribute(tag, "aria-label", texts[key]))
    .replace(/<a\s[^>]*data-href-en="([^"]+)"[^>]*>/g, (tag, href) => {
      const spanish = tag.match(/\shref="([^"]+)"/)[1];
      return withAttribute(tag, "href", href).replace("data-href-en", `data-href-es="${spanish}" data-href-en`);
    });
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  mkdirSync(new URL("en/", WEB), { recursive: true });
  writeFileSync(new URL("en/index.html", WEB), englishHome());
}
