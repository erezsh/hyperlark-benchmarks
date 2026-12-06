// The C workload, on the grammar and declarations that tools/c.py writes to
// inputs/c/: C read with no symbol table, so a typedef name is an identifier
// and some declarations have more than one parse. `c` returns the one parse
// of each top-level declaration that the library chooses.
import { hyperlarkChosen, nearleyFirst, treeChecker, treeData } from "./tree_libs.mjs";

const data = treeData("c");
const declarations = data.texts.map(([text]) => text);

export const cWorkloads = {
  // Each declaration is its own reference: the result must be a parse of it.
  c: { targets: declarations, expected: declarations, same: treeChecker(data) },
};

// Calls bench(workload, library, build) for each row, in this order.
export function cRows(bench) {
  bench("c", "hyperlark", () => hyperlarkChosen("c"));
  bench("c", "nearley", () => nearleyFirst(data, new CLexer()));
}

// The lexer interface nearley's parser calls: reset, next, save, formatError.
// One regular expression of c.json's patterns and strings, longest strings
// first; a keyword is read as an identifier, then looked up.
class CLexer {
  constructor() {
    const terms = Object.entries(data.terminals);
    const escape = (s) => s.replace(/[.*+?^${}()|[\]\\/-]/g, "\\$&");
    this.words = new Map(terms.filter(([, [kind, text]]) => kind === "string" && /^\w+$/.test(text)).map(([n, [, text]]) => [text, n]));
    const others = terms.filter(([, [kind, text]]) => kind === "string" && !this.words.has(text))
      .sort(([, [, a]], [, [, b]]) => b.length - a.length);
    const parts = [`(${data.blank})`];
    for (const n of ["STRING_LITERAL", "F_CONSTANT", "I_CONSTANT", "IDENTIFIER"]) parts.push(`(${data.terminals[n][1]})`);
    for (const [, [, text]] of others) parts.push(`(${escape(text)})`);
    this.re = new RegExp(parts.join("|"), "y");
    this.names = ["BLANK", "STRING_LITERAL", "F_CONSTANT", "I_CONSTANT", "IDENTIFIER", ...others.map(([n]) => n)];
  }
  reset(chunk) {
    this.buf = chunk;
    this.re.lastIndex = 0;
  }
  next() {
    for (;;) {
      if (this.re.lastIndex >= this.buf.length) return undefined;
      const at = this.re.lastIndex;
      const m = this.re.exec(this.buf);
      if (!m) throw new Error(`no token at ${at}: ${this.buf.slice(at, at + 30)}`);
      // The group that matched: c.json's patterns have no groups of their own.
      let i = 1;
      while (m[i] === undefined) i++;
      let type = this.names[i - 1];
      if (type === "BLANK") continue;
      if (type === "IDENTIFIER") type = this.words.get(m[0]) ?? type;
      return { type, text: m[0], value: m[0] };
    }
  }
  save() {}
  formatError(tok) {
    return `unexpected ${tok.text}`;
  }
}
