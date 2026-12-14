// The C workload, on the grammar and declarations that tools/c.py writes to
// inputs/c/: C read with no symbol table, so a typedef name is an identifier
// and some declarations have more than one parse. `c` returns the one parse
// of each top-level declaration that the library chooses, as [rule, child,
// ...] arrays with [terminal, text] at the leaves, which must be a parse of
// the declaration under the grammar.
import { INPUTS, hl, load, read } from "./common.mjs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";

const C = path.join(INPUTS, "c");
const cData = JSON.parse(read(path.join(C, "c.json")));
export const cDeclarations = cData.declarations.map(([text]) => text);
const cLark = read(path.join(C, "c.lark"));
const nearleyMod = await load("nearley", () => import("nearley"));

// Whether `tree` is a parse of the declaration `text`: its root is the start
// symbol, each node and its children's symbols are a rule, and its leaves,
// read left to right, are the declaration's tokens.
const ruleSet = new Set(Object.entries(cData.rules).flatMap(([lhs, alts]) => alts.map((a) => [lhs, ...a].join(" "))));
const tokensOf = new Map(cData.declarations);
export function isCParse(tree, text) {
  const seen = [];
  const ok = (node) => {
    if (!Array.isArray(node) || node.length < 2 || typeof node[0] !== "string") return false;
    const [label, ...kids] = node;
    if (kids.length === 1 && typeof kids[0] === "string") {
      seen.push([label, kids[0]]);
      return !Object.hasOwn(cData.rules, label);
    }
    return kids.every((k) => Array.isArray(k) && k.length > 0) &&
      ruleSet.has([label, ...kids.map((k) => k[0])].join(" ")) && kids.every(ok);
  };
  return Array.isArray(tree) && tree[0] === cData.start && ok(tree) && isDeepStrictEqual(seen, tokensOf.get(text));
}

// Calls bench(workload, library, build) for each row, in this order.
export function cRows(bench) {
  // Earley with the `basic` lexer. The default, ambiguity: "resolve", leaves
  // the one parse that Earley chooses.
  bench("c", "hyperlark", () => {
    const p = hl(cLark, { parser: "earley", lexer: "basic" });
    const lists = (node) =>
      node.data === undefined ? [node.type, String(node.value)] : [node.data, ...node.children.map(lists)];
    return (t) => lists(p.parse(t));
  });

  // nearley has no way to choose one parse: it builds them all, and the row
  // takes the first.
  bench("c", "nearley", () => {
    const grammar = nearleyGrammar();
    return (t) => nearleyParse(grammar, t)[0];
  });
}

// The lexer interface nearley's parser calls: reset, next, save, formatError.
// One regular expression of c.json's patterns and strings, longest strings
// first; a keyword is read as an identifier, then looked up.
class CLexer {
  constructor() {
    const terms = Object.entries(cData.terminals);
    const escape = (s) => s.replace(/[.*+?^${}()|[\]\\/-]/g, "\\$&");
    this.words = new Map(terms.filter(([, [kind, text]]) => kind === "string" && /^\w+$/.test(text)).map(([n, [, text]]) => [text, n]));
    const others = terms.filter(([, [kind, text]]) => kind === "string" && !this.words.has(text))
      .sort(([, [, a]], [, [, b]]) => b.length - a.length);
    const parts = [`(${cData.blank})`];
    for (const n of ["STRING_LITERAL", "F_CONSTANT", "I_CONSTANT", "IDENTIFIER"]) parts.push(`(${cData.terminals[n][1]})`);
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

// The C rules for nearley, on the tokens of CLexer. Each rule builds its
// node as the workload's arrays.
function nearleyGrammar() {
  const { Rule, Grammar } = nearleyMod.default ?? nearleyMod;
  const leaf = (x) => (Array.isArray(x) ? x : [x.type, x.value]);
  const rules = Object.entries(cData.rules).flatMap(([lhs, alts]) =>
    alts.map((a) => new Rule(
      lhs,
      a.map((s) => (Object.hasOwn(cData.rules, s) ? s : { type: s })),
      (d) => [lhs, ...d.map(leaf)],
    )));
  const grammar = new Grammar(rules, cData.start);
  grammar.lexer = new CLexer();
  return grammar;
}

// Every parse of `text`.
function nearleyParse(grammar, text) {
  const { Parser } = nearleyMod.default ?? nearleyMod;
  const p = new Parser(grammar);
  p.feed(text);
  return p.results;
}
