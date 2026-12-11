const MAX_RESULTS = 6;
const HOUSE_NUMBER = /^\d+-\d+$/;
const GENERIC_WORDS = new Set(["calle", "avenida", "av", "ave", "street"]);

/** The words of a text, without accents, capitals or punctuation. */
const words = (text) =>
  text
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .toLowerCase()
    .split(/[^\p{L}\d-]+/u)
    .filter((word) => word && !HOUSE_NUMBER.test(word));

/** Finds streets the way people write them: "av. loja", "remigio crespo 5-43", "Loja y 12 de Abril". */
export class StreetFinder {
  #streets;

  /** @param streets entries of info/calles.json: name (n), other names (o), zones (z) and cross streets (c). */
  constructor(streets) {
    this.#streets = streets.map((street) => ({ street, names: [street.n, ...(street.o ?? [])].map(words) }));
  }

  /** The streets that fit what was typed, the closest first. */
  find(typed) {
    const found = this.#match(typed);
    if (found.length) return found;
    // A corner, "this and that": the first street answers.
    const [first, second] = typed.split(/\s+(?:y|and)\s+|\s*,\s*/i);
    return second === undefined ? [] : this.#match(first);
  }

  #match(typed) {
    const all = words(typed);
    const wanted = all.filter((word) => !GENERIC_WORDS.has(word));
    if (!wanted.length) return [];
    return this.#streets
      .map(({ street, names }) => ({ street, score: Math.min(...names.map((name) => score(name, wanted))) }))
      .filter((match) => match.score < Infinity)
      .sort((a, b) => a.score - b.score || a.street.n.localeCompare(b.street.n, "es"))
      .slice(0, MAX_RESULTS)
      .map((match) => match.street);
  }
}

/** The lower, the better; Infinity if the name lacks a word. */
function score(name, wanted) {
  if (!wanted.every((word) => name.some((part) => part.startsWith(word)))) return Infinity;
  const own = name.filter((word) => !GENERIC_WORDS.has(word));
  const extraWords = Math.abs(own.length - wanted.length);
  return (own[0]?.startsWith(wanted[0]) ? 0 : 10) + (wanted.every((word) => own.includes(word)) ? 0 : 5) + extraWords;
}
