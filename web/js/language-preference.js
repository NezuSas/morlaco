import { LANGUAGES } from "./texts.js";

const STORAGE_KEY = "morlaco:idioma"; // the same one for every page

/** Remembers the language the person chose, on their device. */
export class LanguagePreference {
  #openStorage;
  #browserLanguages;

  /**
   * @param openStorage gives the storage (a function, because just asking for it fails in some private modes).
   * @param browserLanguages the languages of the browser, in order of preference.
   */
  constructor(openStorage, browserLanguages = []) {
    this.#openStorage = openStorage;
    this.#browserLanguages = [browserLanguages].flat();
  }

  /** The requested or saved language if valid; else English when the browser prefers it; else Spanish. */
  initial(requested = null) {
    const chosen = requested ?? this.#read();
    if (LANGUAGES.includes(chosen)) return chosen;
    const preferred = this.#browserLanguages.find((language) => /^(es|en)\b/i.test(language ?? ""));
    return preferred?.slice(0, 2).toLowerCase() === "en" ? "en" : "es";
  }

  save(language) {
    try {
      this.#openStorage().setItem(STORAGE_KEY, language);
    } catch {
      // Without storage (private mode, for example) the choice just isn't remembered.
    }
  }

  #read() {
    try {
      return this.#openStorage().getItem(STORAGE_KEY);
    } catch {
      return null;
    }
  }
}
