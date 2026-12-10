import { LANGUAGES, TEXTS } from "./texts.js";

const DEFAULT_LANGUAGE = "es";

/** Gives the texts in the chosen language. It knows nothing about the page. */
export class Translator {
  #texts;
  #language;

  constructor(language = DEFAULT_LANGUAGE, texts = TEXTS) {
    this.#texts = texts;
    this.use(language);
  }

  get language() {
    return this.#language;
  }

  get otherLanguage() {
    return this.#language === "es" ? "en" : "es";
  }

  /** The language code for Intl and for the lang attribute. */
  get locale() {
    return this.#language === "en" ? "en" : "es-EC";
  }

  /** Switches language; an unknown one falls back to Spanish. */
  use(language) {
    this.#language = LANGUAGES.includes(language) ? language : DEFAULT_LANGUAGE;
  }

  /** The text of a key in the current language, with its variables. */
  text(key, variables = {}) {
    const value = this.#texts[this.#language][key] ?? this.#texts[DEFAULT_LANGUAGE][key];
    if (value === undefined) throw new Error(`Missing text "${key}"`);
    if (typeof value === "function") return value(variables);
    if (typeof value !== "string") return value;
    return value.replace(/\{(\w+)\}/g, (_, name) => String(variables[name] ?? ""));
  }

  /** "a, b y c" or "a, b and c". */
  list(items) {
    if (items.length <= 1) return items.join("");
    return `${items.slice(0, -1).join(", ")} ${this.text("and")} ${items.at(-1)}`;
  }

  /** The name of the weekday (1 = Monday). */
  weekday(isoDay) {
    return this.text("weekdays")[isoDay - 1];
  }

  /** The time as it is, or "midnight". */
  time(hour) {
    return hour === "24:00" || hour === "00:00" ? this.text("midnight") : hour;
  }

  /** The keys that some language lacks, as "language:key". */
  missingKeys() {
    const all = new Set(LANGUAGES.flatMap((language) => Object.keys(this.#texts[language])));
    return LANGUAGES.flatMap((language) =>
      [...all].filter((key) => !(key in this.#texts[language])).map((key) => `${language}:${key}`),
    );
  }
}
