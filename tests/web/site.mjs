// What the web tests share: where the site is and how to read its files.

import { readdirSync, readFileSync } from "node:fs";

export const SITE = new URL("../../web/", import.meta.url);
export const PAGES = ["index.html", "datos.html", "cartel.html", "basura.html"];

/** The text of a file of the site. */
export const read = (path) => readFileSync(new URL(path, SITE), "utf8");

/** Every script of the site, with its name and source. */
export const scripts = () => readdirSync(new URL("js/", SITE)).map((name) => ({ name, source: read(`js/${name}`) }));
