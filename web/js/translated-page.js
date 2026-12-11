import { LanguagePreference } from "./language-preference.js";
import { Translator } from "./translator.js";

/** A page in Spanish and English: fills the marked texts and handles the language button. */
export class TranslatedPage {
  constructor({
    translator = new Translator(),
    preference = new LanguagePreference(() => localStorage, navigator.languages ?? [navigator.language]),
  } = {}) {
    this.translator = translator;
    this.preference = preference;
  }

  static start() {
    return new this().start();
  }

  /** The key of the title of the page; each page gives its own. */
  get titleKey() {
    throw new Error(`${this.constructor.name} does not say its titleKey`);
  }

  /** The language the address asks for, if any. */
  get requestedLanguage() {
    return null;
  }

  async start() {
    this.translator.use(this.preference.initial(this.requestedLanguage));
    this.render();
    const button = this.byId("language");
    button.hidden = false;
    button.addEventListener("click", () => this.switchLanguage());
  }

  switchLanguage() {
    this.translator.use(this.translator.otherLanguage);
    this.preference.save(this.translator.language);
    this.render();
  }

  /** Fills the marked texts; each page adds what it draws on its own. */
  render() {
    document.documentElement.lang = this.translator.locale;
    document.title = this.text(this.titleKey);
    for (const node of document.querySelectorAll("[data-t]")) node.textContent = this.text(node.dataset.t);
    for (const node of document.querySelectorAll("[data-t-html]")) node.innerHTML = this.text(node.dataset.tHtml);
    for (const node of document.querySelectorAll("[data-t-aria-label]")) node.setAttribute("aria-label", this.text(node.dataset.tAriaLabel));
    for (const node of document.querySelectorAll("[data-t-alt]")) node.setAttribute("alt", this.text(node.dataset.tAlt));
    for (const node of document.querySelectorAll("[data-href-en]")) {
      node.dataset.hrefEs ??= node.getAttribute("href");
      node.setAttribute("href", this.translator.language === "en" ? node.dataset.hrefEn : node.dataset.hrefEs);
    }
    this.byId("language").lang = this.translator.otherLanguage;
  }

  text(key, variables) {
    return this.translator.text(key, variables);
  }

  byId(id) {
    return document.getElementById(id);
  }
}
