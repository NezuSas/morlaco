import { element } from "./elements.js";
import { OpenData } from "./open-data.js";
import { StreetFinder } from "./street-finder.js";
import { TranslatedPage } from "./translated-page.js";
import { zoneSchedule } from "./zone-schedule.js";

const OUTSIDE = 0;
const CALENDARS = "webcal://nezusas.github.io/morlaco/datos/recoleccion/calendarios/";
/** Where a calendar link is opened by the phone itself. */
const APPLE = /iPhone|iPad|Macintosh/;

/** The garbage days from the street. Nothing that is typed leaves the phone. */
export class GarbagePage extends TranslatedPage {
  #file = null;
  #finder = new StreetFinder([]);
  #loading = true;
  #street = null;
  #cross = "";

  constructor({ data = new OpenData(), ...rest } = {}) {
    super(rest);
    this.data = data;
  }

  get titleKey() {
    return "garbagePageTitle";
  }

  get requestedLanguage() {
    return new URLSearchParams(location.search).get("lang");
  }

  async start() {
    await super.start();
    this.byId("street").addEventListener("input", () => this.#type());
    this.byId("search").addEventListener("submit", (event) => {
      event.preventDefault();
      this.byId("streets").querySelector("button")?.click();
    });
    this.#file = await this.data.streetZones();
    this.#loading = false;
    if (this.#file) this.#finder = new StreetFinder(this.#file.calles);
    // What was typed while the streets were loading is searched now.
    this.#type();
  }

  render() {
    super.render();
    this.byId("street").placeholder = this.text("garbageExample");
    this.#showStreets();
    this.#showAnswer();
  }

  #type() {
    this.#street = null;
    this.#showStreets();
    this.#showAnswer();
  }

  #choose(street) {
    this.byId("street").value = street.n;
    this.byId("street").blur(); // closes the keyboard, to see the answer
    this.#street = street;
    this.#cross = "";
    this.#showStreets();
    this.#showAnswer();
  }

  /** The streets that fit what is being typed, until one is chosen. */
  #showStreets() {
    const typed = this.byId("street").value.trim();
    const streets = this.#street || !this.#file ? [] : this.#finder.find(typed);
    this.byId("streets").replaceChildren(...streets.map((street) => this.#streetButton(street)));
    this.byId("message").textContent = this.#message(typed, streets);
  }

  #message(typed, streets) {
    if (!this.#loading && !this.#file) return this.text("garbageNoData");
    const searched = !this.#loading && !this.#street && typed.length > 2;
    return searched && !streets.length ? this.text("garbageNotFound") : "";
  }

  #streetButton(street) {
    const button = element("button", { type: "button" }, street.n);
    button.addEventListener("click", () => this.#choose(street));
    return element("li", {}, button);
  }

  #showAnswer() {
    const parts = [];
    if (this.#street) {
      const several = this.#street.z.length > 1;
      const zones = (several && this.#street.c[this.#cross]) || this.#street.z;
      if (several) parts.push(element("p", { class: "notice" }, this.text("garbageConfirm")), this.#crossSelect());
      if (this.#cross && zones.length > 1) parts.push(element("p", { class: "notice" }, this.text("garbageStillConfirm")));
      parts.push(...zones.map((zone) => this.#zoneCard(zone)));
    }
    this.byId("answer").replaceChildren(...parts);
  }

  #crossSelect() {
    const select = element("select", { id: "cross" });
    const names = Object.keys(this.#street.c).sort((a, b) => a.localeCompare(b, "es"));
    select.append(new Option(this.text("garbageCrossNone"), ""), ...names.map((name) => new Option(name)));
    select.value = this.#cross;
    select.addEventListener("change", () => {
      this.#cross = select.value;
      this.#showAnswer();
      this.byId("cross").focus();
    });
    return element("div", {}, element("label", { for: "cross" }, this.text("garbageCross")), select);
  }

  #zoneCard(number) {
    if (number === OUTSIDE) {
      const rural = this.#file.rural[this.translator.language] ?? this.#file.rural.es;
      return element("div", { class: "zone" }, element("h2", {}, this.text("garbageOutside")), element("p", {}, rural));
    }
    const zone = this.#file.zonas.find((candidate) => candidate.zona === number);
    const [days, recycling] = zoneSchedule(this.translator, zone);
    const folder = this.translator.language === "en" ? "info/en/" : "info/";
    return element(
      "div",
      { class: "zone" },
      element("h2", {}, this.text("posterZone", { zone: number })),
      element("p", { class: "summary" }, days),
      recycling ? element("p", {}, recycling) : null,
      element("p", {}, this.text("garbagePutOut")),
      APPLE.test(navigator.userAgent)
        ? element("a", { class: "action-button", href: `${CALENDARS}zona-${number}.ics` }, this.text("garbageCalendar"))
        : null,
      element("a", { class: "link-block", href: `${folder}basura-zona-${number}.html` }, this.text("garbageZoneMore", { zone: number })),
    );
  }
}
