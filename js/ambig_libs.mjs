// The ambiguous workload: every parse's value of each line of ambig.txt,
// sorted. ambig.lark has no precedence and no associativity, so a line with
// n operators has one parse for each way to bracket them.
import { GRAMMARS, hl, read, treeWalk } from "./common.mjs";
import path from "node:path";

const ambigGrammar = read(path.join(GRAMMARS, "ambig.lark"));
const nearleyMod = await import("nearley");

// Every sum or product of a value of `a` with a value of `b`.
const cross = (a, b, op) => {
  const out = [];
  for (const x of a) for (const y of b) out.push(op === "+" ? x + y : x * y);
  return out;
};
const ascending = (vs) => vs.sort((x, y) => x - y);

// Calls bench(workload, library, build) for each row, in this order.
export function ambigRows(bench) {
  // Earley with the `basic` lexer parses a fixed token stream, as nearley
  // with a lexer does. ambiguity: "explicit" keeps every parse under `_ambig`
  // nodes; the walk turns each node into the values of its parses.
  bench("ambig", "hyperlark", () => {
    const p = hl(ambigGrammar, { parser: "earley", lexer: "basic", ambiguity: "explicit" });
    const tf = treeWalk({
      start: (c) => c[0],
      number: (c) => [Number(c[0].value)],
      add: (c) => cross(c[0], c[1], "+"),
      mul: (c) => cross(c[0], c[1], "*"),
      _ambig: (c) => c.flat(),
    });
    return (t) => ascending(tf(p.parse(t)));
  });

  // nearley returns every parse in `results`, each built by the postprocessors.
  const { Rule, Grammar, Parser } = nearleyMod.default ?? nearleyMod;
  class AmbigLexer {
    re = /[ \t]*(?:([0-9]+)|([+*])|$)/y;
    reset(chunk) {
      this.buf = chunk;
      this.re.lastIndex = 0;
    }
    next() {
      const at = this.re.lastIndex;
      const m = this.re.exec(this.buf);
      if (!m) throw new Error(`no token at ${at}: ${this.buf}`);
      if (m[2] !== undefined) return { type: m[2], text: m[2], value: m[2] };
      if (m[1] !== undefined) return { type: "int", text: m[1], value: m[1] };
      return undefined; // the end, after any blanks
    }
    save() {}
    formatError(tok) {
      return `unexpected ${tok.text}`;
    }
  }
  const grammar = new Grammar([
    new Rule("start", ["e"], (d) => d[0]),
    new Rule("e", ["e", { literal: "+" }, "e"], (d) => d[0] + d[2]),
    new Rule("e", ["e", { literal: "*" }, "e"], (d) => d[0] * d[2]),
    new Rule("e", [{ type: "int" }], (d) => Number(d[0].text)),
  ]);
  grammar.start = "start";
  grammar.lexer = new AmbigLexer();
  bench("ambig", "nearley", () => (t) => {
    const p = new Parser(grammar);
    p.feed(t);
    return ascending([...p.results]);
  });
}
