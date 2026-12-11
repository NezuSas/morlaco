import { OpenData } from "./open-data.js";
import { zoneSchedule } from "./zone-schedule.js";
import { TranslatedPage } from "./translated-page.js";

const A4_WIDTH_PX = 210 * (96 / 25.4);

/**
 * The printable poster: the QR code that invites people to the app and, if chosen, the garbage
 * schedule of a zone. It prints in Spanish or English, always with a line in the other language.
 */
export class PosterPage extends TranslatedPage {
  #zones = [];

  constructor({ data = new OpenData(), ...rest } = {}) {
    super(rest);
    this.data = data;
  }

  get titleKey() {
    return "posterPageTitle";
  }

  get requestedLanguage() {
    return new URLSearchParams(location.search).get("lang");
  }

  async start() {
    const requestedZone = new URLSearchParams(location.search).get("zona");
    await super.start();
    this.#fitScreen();
    addEventListener("resize", () => this.#fitScreen());
    this.byId("print").addEventListener("click", () => print());
    this.byId("zone").addEventListener("change", () => this.#chooseZone());
    // Without the zones the poster still works, only without a schedule.
    this.#zones = await this.data.zones();
    this.render();
    if (this.#zones.some((zone) => String(zone.zona) === requestedZone)) {
      this.byId("zone").value = requestedZone;
      this.#showZone();
    }
  }

  render() {
    super.render();
    this.byId("other-language").textContent = this.text("posterOtherLanguage");
    this.byId("other-language").lang = this.translator.otherLanguage;
    const select = this.byId("zone");
    const chosen = select.value;
    select.replaceChildren(
      new Option(this.text("posterNoZone"), ""),
      ...this.#zones.map((zone) => new Option(this.text("posterZone", { zone: zone.zona }), zone.zona)),
    );
    select.value = chosen;
    this.#showZone();
  }

  /** The chosen zone goes into the address, so the link leads to the same poster. */
  #chooseZone() {
    const url = new URL(location.href);
    const number = this.byId("zone").value;
    if (number) url.searchParams.set("zona", number);
    else url.searchParams.delete("zona");
    history.replaceState(null, "", url);
    this.#showZone();
  }

  #showZone() {
    const zone = this.#zones.find((candidate) => String(candidate.zona) === this.byId("zone").value);
    this.byId("poster-zone").hidden = !zone;
    if (!zone) return;
    this.byId("zone-title").textContent = this.text("posterZone", { zone: zone.zona });
    this.byId("zone-text").textContent = zoneSchedule(this.translator, zone).join(" ");
  }

  /** On narrow screens the sheet shrinks so it can be seen whole. */
  #fitScreen() {
    const width = document.querySelector(".frame").clientWidth;
    document.documentElement.style.setProperty("--scale", Math.min(1, width / A4_WIDTH_PX).toFixed(3));
  }
}
