// The calc workload: each library's route to the value of every line of
// calc_large.txt, one parse per line.
import { GRAMMARS, hl, load, read, treeWalk } from "./common.mjs";
import path from "node:path";

const calcT = {
  start: (c) => c[0],
  number: (c) => +c[0].value,
  add: (c) => c[0] + c[1],
  sub: (c) => c[0] - c[1],
  mul: (c) => c[0] * c[1],
  div: (c) => c[0] / c[1],
  neg: (c) => -c[0],
  var: () => 1.0,
  assign_var: (c) => c[c.length - 1],
};
const walkCalc = (n) => {
  if (n.data === undefined) return n;
  const c = n.children.map(walkCalc);
  switch (n.data) {
    case "number": return +c[0].value;
    case "add": return c[0] + c[1];
    case "sub": return c[0] - c[1];
    case "mul": return c[0] * c[1];
    case "div": return c[0] / c[1];
    case "neg": return -c[0];
    case "var": return 1.0;
    case "assign_var": return c[c.length - 1];
    default: return c[0];
  }
};

const calcGrammar = read(path.join(GRAMMARS, "calc.lark"));
const peggy = (await load("peggy", () => import("peggy")))?.default;
const { createToken, Lexer, EmbeddedActionsParser } = (await load("chevrotain", () => import("chevrotain"))) ?? {};
const nearleyMod = await load("nearley", () => import("nearley"));

// The lexer interface nearley's parser calls: reset, next, save, formatError.
class CalcLexer {
  re = /[ \t]*(?:((?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)|([a-zA-Z_][a-zA-Z0-9_]*)|([-+*\/()=])|$)/y;
  reset(chunk) {
    this.buf = chunk;
    this.re.lastIndex = 0;
  }
  next() {
    const at = this.re.lastIndex;
    const m = this.re.exec(this.buf);
    if (!m) throw new Error(`no token at ${at}: ${this.buf}`);
    if (m[3] !== undefined) return { type: m[3], text: m[3], value: m[3] };
    if (m[1] !== undefined) return { type: "num", text: m[1], value: m[1] };
    if (m[2] !== undefined) return { type: "name", text: m[2], value: m[2] };
    return undefined; // the end, after any blanks
  }
  save() {}
  formatError(tok) {
    return `unexpected ${tok.text}`;
  }
}

// Calls bench(workload, library, build) for each row, in this order.
export function calcRows(bench) {
  bench("calc", "hyperlark", () => {
    const p = hl(calcGrammar, { parser: "lalr", transformer: calcT });
    return (t) => p.parse(t);
  });
  bench("calc", "hyperlark-tree", () => {
    const p = hl(calcGrammar, { parser: "lalr" });
    return (t) => walkCalc(p.parse(t));
  });
  bench("calc", "hyperlark-earley", () => {
    const p = hl(calcGrammar, { parser: "earley" });
    const tf = treeWalk(calcT);
    return (t) => tf(p.parse(t));
  });
  // nearley with a lexer (the `nearley` row) parses a fixed token stream, and
  // so does Earley with the `basic` lexer.
  bench("calc", "hyperlark-earley-basic", () => {
    const p = hl(calcGrammar, { parser: "earley", lexer: "basic" });
    const tf = treeWalk(calcT);
    return (t) => tf(p.parse(t));
  });
  // nearley without a lexer (the `nearley-scannerless` row) considers every
  // way to split the input into tokens. `dynamic_complete` does too; the default `dynamic` lexer takes one
  // match per terminal at each position.
  bench("calc", "hyperlark-earley-complete", () => {
    const p = hl(calcGrammar, { parser: "earley", lexer: "dynamic_complete" });
    const tf = treeWalk(calcT);
    return (t) => tf(p.parse(t));
  });

  // -------------------------------------------------------------------- peggy
  bench("calc", "peggy", () => {
    const p = peggy.generate(String.raw`
      Start = _ (Name _ "=")? e:Expr { return e; }
      Expr = _ h:Term t:(_ [+-] _ Term)* _ { return t.reduce((a, x) => (x[1] === "+" ? a + x[3] : a - x[3]), h); }
      Term = h:Atom t:(_ [*/] _ Atom)* { return t.reduce((a, x) => (x[1] === "*" ? a * x[3] : a / x[3]), h); }
      Atom = "(" _ e:Expr _ ")" { return e; } / "-" _ a:Atom { return -a; } / Number / Name
      Number = ([0-9]+ ("." [0-9]*)? / "." [0-9]+) ([eE] [+-]? [0-9]+)? { return parseFloat(text()); }
      Name = [a-zA-Z_] [a-zA-Z0-9_]* { return 1.0; }
      _ = [ \t]*
    `);
    return (t) => p.parse(t);
  });

  // --------------------------------------------------------------- chevrotain
  bench("calc", "chevrotain", () => {
    const T = {
      Plus: createToken({ name: "Plus", pattern: /\+/ }),
      Minus: createToken({ name: "Minus", pattern: /-/ }),
      Star: createToken({ name: "Star", pattern: /\*/ }),
      Slash: createToken({ name: "Slash", pattern: /\// }),
      LParen: createToken({ name: "LParen", pattern: /\(/ }),
      RParen: createToken({ name: "RParen", pattern: /\)/ }),
      Equals: createToken({ name: "Equals", pattern: /=/ }),
      NumberLit: createToken({ name: "NumberLit", pattern: /(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?/ }),
      Name: createToken({ name: "Name", pattern: /[a-zA-Z_]\w*/ }),
      WS: createToken({ name: "WS", pattern: /[ \t]+/, group: Lexer.SKIPPED }),
    };
    const all = [T.WS, T.Plus, T.Minus, T.Star, T.Slash, T.LParen, T.RParen, T.Equals, T.NumberLit, T.Name];
    const lexer = new Lexer(all);
    class P extends EmbeddedActionsParser {
      constructor() {
        super(all);
        const $ = this;
        $.RULE("start", () => {
          $.OPTION(() => {
            $.CONSUME(T.Name);
            $.CONSUME(T.Equals);
          });
          return $.SUBRULE($.expr);
        });
        $.RULE("expr", () => {
          let acc = $.SUBRULE($.term);
          $.MANY(() => {
            const op = $.OR([{ ALT: () => $.CONSUME(T.Plus) }, { ALT: () => $.CONSUME(T.Minus) }]);
            const rhs = $.SUBRULE2($.term);
            $.ACTION(() => { acc = op.tokenType === T.Plus ? acc + rhs : acc - rhs; });
          });
          return $.ACTION(() => acc);
        });
        $.RULE("term", () => {
          let acc = $.SUBRULE($.atom);
          $.MANY(() => {
            const op = $.OR([{ ALT: () => $.CONSUME(T.Star) }, { ALT: () => $.CONSUME(T.Slash) }]);
            const rhs = $.SUBRULE2($.atom);
            $.ACTION(() => { acc = op.tokenType === T.Star ? acc * rhs : acc / rhs; });
          });
          return $.ACTION(() => acc);
        });
        $.RULE("atom", () =>
          $.OR([
            { ALT: () => { $.CONSUME(T.LParen); const e = $.SUBRULE($.expr); $.CONSUME(T.RParen); return e; } },
            { ALT: () => { $.CONSUME(T.Minus); const a = $.SUBRULE($.atom); return $.ACTION(() => -a); } },
            { ALT: () => { const t = $.CONSUME(T.NumberLit); return $.ACTION(() => parseFloat(t.image)); } },
            { ALT: () => { $.CONSUME(T.Name); return 1.0; } },
          ]));
        this.performSelfAnalysis();
      }
    }
    const parser = new P();
    return (t) => {
      const lexed = lexer.tokenize(t);
      if (lexed.errors.length) throw new Error("lex error");
      parser.input = lexed.tokens;
      const v = parser.start();
      if (parser.errors.length) throw new Error("parse error: " + parser.errors[0].message);
      return v;
    };
  });

  // -------------------------------------------------------------------- nearley
  // Earley with postprocessors that compute the calc value: on characters
  // (`nearley-scannerless`), and on the tokens of a small lexer (`nearley`).
  bench("calc", "nearley-scannerless", () => {
    const { Rule, Grammar, Parser } = nearleyMod.default ?? nearleyMod;
    const nil = () => null;
    const grammar = new Grammar([
      new Rule("_", [{ test: (x) => x === " " || x === "\t" }, "_"], nil),
      new Rule("_", [], nil),
      new Rule("digit", [{ test: (x) => x >= "0" && x <= "9" }], (d) => d[0]),
      new Rule("digits", ["digit", "digits"], (d) => d[0] + d[1]),
      new Rule("digits", ["digit"], (d) => d[0]),
      new Rule("mantissa", ["digits"], (d) => d[0]),
      new Rule("mantissa", ["digits", { literal: "." }], (d) => d[0] + "."),
      new Rule("mantissa", ["digits", { literal: "." }, "digits"], (d) => d[0] + "." + d[2]),
      new Rule("mantissa", [{ literal: "." }, "digits"], (d) => "." + d[1]),
      new Rule("exp", [{ test: (x) => x === "e" || x === "E" }, "digits"], (d) => "e" + d[1]),
      new Rule("exp", [{ test: (x) => x === "e" || x === "E" }, { test: (x) => x === "+" || x === "-" }, "digits"], (d) => "e" + d[1] + d[2]),
      new Rule("num", ["mantissa"], (d) => parseFloat(d[0])),
      new Rule("num", ["mantissa", "exp"], (d) => parseFloat(d[0] + d[1])),
      new Rule("alpha", [{ test: (x) => /[a-zA-Z_]/.test(x) }], (d) => d[0]),
      new Rule("alnum", ["alpha"], (d) => d[0]),
      new Rule("alnum", ["digit"], (d) => d[0]),
      new Rule("alnums", ["alnum", "alnums"], nil),
      new Rule("alnums", [], nil),
      new Rule("name", ["alpha", "alnums"], () => 1.0),
      new Rule("atom", ["num"], (d) => d[0]),
      new Rule("atom", ["name"], (d) => d[0]),
      new Rule("atom", [{ literal: "(" }, "_", "expr", "_", { literal: ")" }], (d) => d[2]),
      new Rule("atom", [{ literal: "-" }, "_", "atom"], (d) => -d[2]),
      new Rule("term", ["atom"], (d) => d[0]),
      new Rule("term", ["term", "_", { test: (x) => x === "*" || x === "/" }, "_", "atom"], (d) => (d[2] === "*" ? d[0] * d[4] : d[0] / d[4])),
      new Rule("expr", ["term"], (d) => d[0]),
      new Rule("expr", ["expr", "_", { test: (x) => x === "+" || x === "-" }, "_", "term"], (d) => (d[2] === "+" ? d[0] + d[4] : d[0] - d[4])),
      new Rule("start", ["_", "expr", "_"], (d) => d[1]),
      new Rule("start", ["_", "name", "_", { literal: "=" }, "_", "expr", "_"], (d) => d[5]),
    ]);
    grammar.start = "start";
    return (t) => {
      const p = new Parser(grammar);
      p.feed(t);
      if (p.results.length === 0) throw new Error("no parse for: " + t);
      return p.results[0];
    };
  });

  bench("calc", "nearley", () => {
    const { Rule, Grammar, Parser } = nearleyMod.default ?? nearleyMod;
    const lit = (c) => ({ literal: c });
    const id = (d) => d[0];
    const tokenGrammar = new Grammar([
      new Rule("start", ["expr"], id),
      new Rule("start", [{ type: "name" }, lit("="), "expr"], (d) => d[2]),
      new Rule("expr", ["expr", lit("+"), "term"], (d) => d[0] + d[2]),
      new Rule("expr", ["expr", lit("-"), "term"], (d) => d[0] - d[2]),
      new Rule("expr", ["term"], id),
      new Rule("term", ["term", lit("*"), "atom"], (d) => d[0] * d[2]),
      new Rule("term", ["term", lit("/"), "atom"], (d) => d[0] / d[2]),
      new Rule("term", ["atom"], id),
      new Rule("atom", [{ type: "num" }], (d) => parseFloat(d[0].text)),
      new Rule("atom", [{ type: "name" }], () => 1.0),
      new Rule("atom", [lit("("), "expr", lit(")")], (d) => d[1]),
      new Rule("atom", [lit("-"), "atom"], (d) => -d[1]),
    ]);
    tokenGrammar.start = "start";
    tokenGrammar.lexer = new CalcLexer();
    return (t) => {
      const p = new Parser(tokenGrammar);
      p.feed(t);
      if (p.results.length === 0) throw new Error("no parse for: " + t);
      return p.results[0];
    };
  });
}
