import { AppSharer } from "./app-sharer.js";
import { TranslatedPage } from "./translated-page.js";

const COPIED_NOTICE_MS = 4000;

/** The home page: invites people to the app, with its screenshots, and to tell a neighbour. */
export class HomePage extends TranslatedPage {
  constructor({ sharer = new AppSharer(), ...rest } = {}) {
    super(rest);
    this.sharer = sharer;
  }

  get titleKey() {
    return "homePageTitle";
  }

  /** The English home page (en/) starts in English whatever was saved. */
  get requestedLanguage() {
    return document.documentElement.dataset.language ?? null;
  }

  async start() {
    await super.start();
    for (const button of document.querySelectorAll("[data-share]")) {
      button.hidden = false;
      button.addEventListener("click", () => this.share());
    }
  }

  render() {
    super.render();
    this.#showScreenshots();
  }

  async share() {
    if (!(await this.sharer.share(this.text("homeShareText")))) return;
    const notice = document.querySelector(".copied-notice");
    notice.textContent = this.text("homeCopied");
    setTimeout(() => (notice.textContent = ""), COPIED_NOTICE_MS);
  }

  /**
   * The app's screenshots in the language of the page: the English ones are in images/en/ with
   * the same name. Only the folder changes, so the day or night version is kept.
   */
  #showScreenshots() {
    const folder = this.translator.language === "en" ? "images/en/" : "images/";
    for (const [selector, attribute] of [["img", "src"], ["source", "srcset"]]) {
      for (const node of document.querySelectorAll(`picture ${selector}[${attribute}^="images/"]`)) {
        const path = node.getAttribute(attribute);
        const localized = path.replace(/^images\/(en\/)?/, folder);
        if (localized !== path) node.setAttribute(attribute, localized);
      }
    }
  }
}
