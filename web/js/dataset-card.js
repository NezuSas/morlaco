import { element } from "./elements.js";

const TIME_ZONE = "America/Guayaquil";

/** The card of one dataset of the catalog. */
export class DatasetCard {
  #translator;
  #status;

  /** @param status when each source was last updated (datos/estado.json), or null. */
  constructor(translator, status) {
    this.#translator = translator;
    this.#status = status;
  }

  render(dataset) {
    // The catalog carries its own English description; fields and paths are not translated.
    const texts = this.#translator.language === "en" && dataset.en ? { ...dataset, ...dataset.en } : dataset;
    return element(
      "article",
      { class: "dataset", id: dataset.id },
      element("h4", {}, texts.titulo),
      element("p", {}, texts.descripcion),
      element("p", {}, this.#link(dataset)),
      this.#facts(texts),
      this.#fields(texts.campos ?? {}),
      element("p", { class: "detail" }, this.updated(dataset)),
    );
  }

  /** "Updated on …", when the dataset's source appears in the status. */
  updated(dataset) {
    const text = (key, variables) => this.#translator.text(key, variables);
    if (!dataset.fuente_morlaco) return dataset.frecuencia === "a mano" ? text("dataManual") : null;
    const source = this.#status?.[dataset.fuente_morlaco];
    if (!source?.actualizado) return null;
    const format = new Intl.DateTimeFormat(this.#translator.locale, { dateStyle: "long", timeStyle: "short", timeZone: TIME_ZONE });
    const when = format.format(new Date(source.actualizado));
    // "7:37 a. m." already ends with a period: no second one.
    const updated = text("dataUpdated", { date: when.endsWith(".") ? when : `${when}.` });
    return source.ok ? updated : `${updated} ${text("dataFailed")}`;
  }

  /** The path of the file, as a link when it is a single file. */
  #link(dataset) {
    const path = element("code", {}, dataset.archivo);
    const isOneFile = !dataset.archivo.includes(",") && !dataset.archivo.includes("zona-N");
    return isOneFile && dataset.url ? element("a", { href: dataset.url }, path) : path;
  }

  #facts(texts) {
    const rows = [
      ["dataFormat", texts.formato],
      ["dataFrequency", texts.frecuencia],
      ["source", texts.fuente],
      ["dataLicense", texts.licencia],
    ];
    return element(
      "dl",
      { class: "dataset-facts" },
      ...rows.flatMap(([key, value]) => [element("dt", {}, this.#translator.text(key)), element("dd", {}, value)]),
    );
  }

  #fields(fields) {
    const entries = Object.entries(fields);
    if (!entries.length) return null;
    return element(
      "details",
      { class: "dataset-fields" },
      element("summary", {}, this.#translator.text("dataFields", { count: entries.length })),
      element("dl", {}, ...entries.flatMap(([name, description]) => [element("dt", {}, element("code", {}, name)), element("dd", {}, description)])),
    );
  }
}
