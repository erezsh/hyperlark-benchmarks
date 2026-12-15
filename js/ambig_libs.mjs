// The ambiguous workloads. ambig.lark has no precedence and no
// associativity, so a line of ambig.txt with n operators has one parse for
// each way to bracket them. `ambig` returns every parse's value of each line,
// sorted. `ambig_resolve` returns one parse of each line, as
// [operator, left, right] arrays; lezer has only this row. Which parse a library chooses is up to it,
// so the check is that the result is a parse of its line.
import { everyParseWalk, GRAMMARS, hl, load, read, treeWalk } from "./common.mjs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";

const ambigGrammar = read(path.join(GRAMMARS, "ambig.lark"));
const nearleyMod = await load("nearley", () => import("nearley"));
const lezerMod = await load("lezer", () => import("@lezer/generator"));

// Every sum or product of a value of `a` with a value of `b`.
const cross = (a, b, op) => {
  const out = [];
  for (const x of a) for (const y of b) out.push(op === "+" ? x + y : x * y);
  return out;
};
const ascending = (vs) => vs.sort((x, y) => x - y);

// Whether `tree` is a parse of `line`: its numbers and operators, read left
// to right, are the line's.
export function isParseOf(tree, line) {
  const flat = (t) => (typeof t === "number" ? [String(t)] : [...flat(t[1]), t[0], ...flat(t[2])]);
  return isDeepStrictEqual(flat(tree), line.match(/\d+|[+*]/g));
}

// The lexer interface nearley's parser calls: reset, next, save, formatError.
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

// Calls bench(workload, library, build) for each row, in this order.
export function ambigRows(bench) {
  // Earley with the `basic` lexer parses a fixed token stream, as nearley
  // with a lexer does. ambiguity: "explicit" keeps every parse under `_ambig`
  // nodes; the walk turns each node into the values of its parses.
  bench("ambig", "hyperlark", () => {
    const p = hl(ambigGrammar, { parser: "earley", lexer: "basic", ambiguity: "explicit" });
    const values = everyParseWalk(({ data, children: c }, walk) => {
      if (data === "number") return [Number(c[0].value)];
      if (data === "add") return cross(walk(c[0]), walk(c[1]), "+");
      if (data === "mul") return cross(walk(c[0]), walk(c[1]), "*");
      return c.flatMap((child) => walk(child)); // _ambig, and start's one child
    });
    return (t) => ascending(values(p.parse(t)));
  });

  // The default, ambiguity: "resolve", leaves the one parse that Earley chooses.
  bench("ambig_resolve", "hyperlark", () => {
    const p = hl(ambigGrammar, { parser: "earley", lexer: "basic" });
    const tf = treeWalk({
      start: (c) => c[0],
      number: (c) => Number(c[0].value),
      add: (c) => ["+", c[0], c[1]],
      mul: (c) => ["*", c[0], c[1]],
    });
    return (t) => tf(p.parse(t));
  });

  // nearley returns every parse in `results`, each built by the postprocessors.
  bench("ambig", "nearley", () => {
    const grammar = nearleyGrammar((a, b) => a + b, (a, b) => a * b);
    return (t) => ascending([...nearleyParse(grammar, t)]);
  });

  // nearley has no way to choose one parse: it builds them all, and the row
  // takes the first.
  bench("ambig_resolve", "nearley", () => {
    const grammar = nearleyGrammar((a, b) => ["+", a, b], (a, b) => ["*", a, b]);
    return (t) => nearleyParse(grammar, t)[0];
  });

  bench("ambig_resolve", "lezer", () => {
    const parser = lezerMod.buildParser(LEZER_GRAMMAR);
    return (t) => lezerBracketing(parser.parse(t), t);
  });
}

// ambig.lark for lezer. Lezer's LR parser splits into parallel stacks (GLR)
// only at its `~` markers, and keeps at most a few of them, so it returns one
// parse, which it chooses. The tree names the operators, so the walk can
// read the bracketing.
const LEZER_GRAMMAR = `
  @top Start { Expr }
  Expr { Expr ~op Plus Expr ~op | Expr ~op Times Expr ~op | Int }
  @skip { space }
  @tokens {
    Int { @digit+ }
    Plus { "+" }
    Times { "*" }
    space { $[ \t]+ }
  }
`;

// A lezer tree's bracketing: a number, or [operator, left, right].
function lezerBracketing(tree, text) {
  const cursor = tree.cursor();
  cursor.firstChild(); // Start's one child, an Expr
  const walk = () => {
    cursor.firstChild();
    let out;
    if (cursor.name === "Int") {
      out = Number(text.slice(cursor.from, cursor.to));
    } else {
      const left = walk();
      cursor.nextSibling();
      const op = cursor.name === "Plus" ? "+" : "*";
      cursor.nextSibling();
      out = [op, left, walk()];
    }
    cursor.parent();
    return out;
  };
  return walk();
}

// ambig.lark for nearley, on the tokens of AmbigLexer. `add` and `mul` build
// the value of a sum and of a product from the values of its operands.
function nearleyGrammar(add, mul) {
  const { Rule, Grammar } = nearleyMod.default ?? nearleyMod;
  const grammar = new Grammar([
    new Rule("start", ["e"], (d) => d[0]),
    new Rule("e", ["e", { literal: "+" }, "e"], (d) => add(d[0], d[2])),
    new Rule("e", ["e", { literal: "*" }, "e"], (d) => mul(d[0], d[2])),
    new Rule("e", [{ type: "int" }], (d) => Number(d[0].text)),
  ]);
  grammar.start = "start";
  grammar.lexer = new AmbigLexer();
  return grammar;
}

// Every parse of `text`.
function nearleyParse(grammar, text) {
  const { Parser } = nearleyMod.default ?? nearleyMod;
  const p = new Parser(grammar);
  p.feed(text);
  return p.results;
}
