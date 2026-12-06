// The ATIS workloads, on the grammar and sentences that tools/atis.py writes
// to inputs/atis/. `atis` returns every parse of each sentence, each a tree of
// its own: as many as the number published with the sentence, all different,
// and all parses of the sentence under the grammar. `atis_resolve` returns
// the one parse that the library chooses. The grammar's terminals are the
// word categories.
import { hyperlarkChosen, hyperlarkEvery, nearleyEvery, nearleyFirst, treeChecker, treeData } from "./tree_libs.mjs";

const data = treeData("atis");
const isParse = treeChecker(data);
const sentences = data.texts.map(([text]) => text);
const everyParse = (trees, [text, n]) =>
  trees.length === n && new Set(trees.map((t) => JSON.stringify(t))).size === n && trees.every((t) => isParse(t, text));

export const atisWorkloads = {
  atis: { targets: sentences, expected: sentences.map((s, i) => [s, data.parses[i]]), same: everyParse },
  // Each sentence is its own reference: the result must be a parse of it.
  atis_resolve: { targets: sentences, expected: sentences, same: isParse },
};

// Calls bench(workload, library, build) for each row, in this order.
export function atisRows(bench) {
  bench("atis", "hyperlark", () => hyperlarkEvery("atis"));
  bench("atis_resolve", "hyperlark", () => hyperlarkChosen("atis"));
  bench("atis", "nearley", () => nearleyEvery(data, new AtisLexer()));
  bench("atis_resolve", "nearley", () => nearleyFirst(data, new AtisLexer()));
}

// The lexer interface nearley's parser calls: reset, next, save, formatError.
// A token is a word, its type the word's category.
class AtisLexer {
  category = new Map(Object.entries(data.lexicon).flatMap(([c, words]) => words.map((w) => [w, c])));
  reset(chunk) {
    this.words = chunk.split(/\s+/).filter((w) => w);
    this.at = 0;
  }
  next() {
    if (this.at === this.words.length) return undefined;
    const w = this.words[this.at++];
    const type = this.category.get(w);
    if (type === undefined) throw new Error(`no category for ${w}`);
    return { type, text: w, value: w };
  }
  save() {}
  formatError(tok) {
    return `unexpected ${tok.text}`;
  }
}
