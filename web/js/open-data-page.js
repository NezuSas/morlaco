import { DatasetCard } from "./dataset-card.js";
import { element } from "./elements.js";
import { OpenData } from "./open-data.js";
import { TranslatedPage } from "./translated-page.js";

/** The open data page: the catalog of files with the last update of each source. */
export class OpenDataPage extends TranslatedPage {
  #catalog = null;
  #status = null;

  constructor({ data = new OpenData(), ...rest } = {}) {
    super(rest);
    this.data = data;
  }

  get titleKey() {
    return "dataPageTitle";
  }

  async start() {
    await super.start();
    [this.#catalog, this.#status] = await Promise.all([this.data.catalog(), this.data.status()]);
    if (!this.#catalog) this.byId("catalog-loading").dataset.tHtml = "dataNoCatalog";
    else this.byId("catalog-loading").remove();
    this.render();
    // The catalog was not there yet when the browser looked for the dataset of the address.
    if (location.hash) document.getElementById(decodeURIComponent(location.hash.slice(1)))?.scrollIntoView();
  }

  render() {
    super.render();
    if (this.#catalog) this.byId("catalog-list").replaceChildren(...this.#topics());
  }

  #topics() {
    const card = new DatasetCard(this.translator, this.#status);
    const names = this.text("dataTopics");
    const topics = new Map();
    for (const dataset of this.#catalog.conjuntos) topics.set(dataset.tema, [...(topics.get(dataset.tema) ?? []), dataset]);
    return [...topics].map(([topic, datasets]) =>
      element("section", { class: "topic" }, element("h3", {}, names[topic] ?? topic), ...datasets.map((dataset) => card.render(dataset))),
    );
  }
}
