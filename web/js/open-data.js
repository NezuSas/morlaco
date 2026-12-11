/** Reads Morlaco's public files. Each one is null when it cannot be read. */
export class OpenData {
  #fetch;

  constructor(fetchFile = (path) => fetch(path)) {
    this.#fetch = fetchFile;
  }

  /** The catalog of files. */
  catalog() {
    return this.#read("../datos/indice.json");
  }

  /** When each source was updated, and whether it failed. */
  status() {
    return this.#read("../datos/estado.json");
  }

  /** The garbage collection zones, in order. */
  async zones() {
    const collection = await this.#read("../datos/recoleccion/zonas.geojson");
    const zones = collection?.features.map((feature) => feature.properties) ?? [];
    return zones.sort((a, b) => a.zona - b.zona);
  }

  /** The streets and their garbage zones. */
  streetZones() {
    return this.#read("info/calles.json");
  }

  async #read(path) {
    try {
      const response = await this.#fetch(path);
      return response.ok ? await response.json() : null;
    } catch {
      return null;
    }
  }
}
