// The JSON workloads, json and scan: each library's route to the value of
// the input, which must deep-equal JSON.parse's.
import { GRAMMARS, hl, load, read, setMember, treeWalk } from "./common.mjs";
import path from "node:path";

// LALR: an embedded transformer computes the value. Its callbacks run right
// after the WASM parse, in the same call.
const jsonValueT = {
  number: (c) => +c[0].value,
  string: (c) => JSON.parse(c[0].value),
  true: () => true,
  false: () => false,
  null: () => null,
  array: (c) => c,
  object: (c) => {
    const o = {};
    for (let i = 0; i < c.length; i++) setMember(o, c[i][0], c[i][1]);
    return o;
  },
  pair: (c) => [JSON.parse(c[0].value), c[1]],
};
// A tree, then a plain walk over it, for the "tree first" rows.
const walkJson = (n) => {
  switch (n.data) {
    case "number": return +n.children[0].value;
    case "string": return JSON.parse(n.children[0].value);
    case "true": return true;
    case "false": return false;
    case "null": return null;
    case "array": return n.children.map(walkJson);
    case "object": return Object.fromEntries(n.children.map(walkJson));
    case "pair": return [JSON.parse(n.children[0].value), walkJson(n.children[1])];
    default: return walkJson(n.children[0]);
  }
};

const jsonGrammar = read(path.join(GRAMMARS, "json.lark"));

// ---------------------------------------------------------------------- peggy
const peggy = (await load("peggy", () => import("peggy")))?.default;
const peggyJson = () => {
  const p = peggy.generate(String.raw`
    Json = _ v:Value _ { return v; }
    Value = Object / Array / String / Number / Bool / Null
    Object = "{" _ m:Members? _ "}" { return m ? Object.fromEntries(m) : {}; }
    Members = h:Member t:(_ "," _ Member)* { return [h, ...t.map(x => x[3])]; }
    Member = k:String _ ":" _ v:Value { return [k, v]; }
    Array = "[" _ e:Elements? _ "]" { return e || []; }
    Elements = h:Value t:(_ "," _ Value)* { return [h, ...t.map(x => x[3])]; }
    String = '"' ([^"\\] / "\\" .)* '"' { return JSON.parse(text()); }
    Number = "-"? [0-9]+ ("." [0-9]+)? ([eE] [+-]? [0-9]+)? { return parseFloat(text()); }
    Bool = ("true" / "false") { return text() === "true"; }
    Null = "null" { return null; }
    _ = [ \t\r\n]*
  `);
  return (t) => p.parse(t);
};

// ----------------------------------------------------------------- chevrotain
const { createToken, Lexer, EmbeddedActionsParser } = (await load("chevrotain", () => import("chevrotain"))) ?? {};
const chevrotainJson = () => {
  const T = {
    LCurly: createToken({ name: "LCurly", pattern: /\{/ }),
    RCurly: createToken({ name: "RCurly", pattern: /\}/ }),
    LSquare: createToken({ name: "LSquare", pattern: /\[/ }),
    RSquare: createToken({ name: "RSquare", pattern: /\]/ }),
    Comma: createToken({ name: "Comma", pattern: /,/ }),
    Colon: createToken({ name: "Colon", pattern: /:/ }),
    True: createToken({ name: "True", pattern: /true/ }),
    False: createToken({ name: "False", pattern: /false/ }),
    Null: createToken({ name: "Null", pattern: /null/ }),
    StringLit: createToken({ name: "StringLit", pattern: /"(?:[^"\\]|\\.)*"/ }),
    NumberLit: createToken({ name: "NumberLit", pattern: /-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/ }),
    WS: createToken({ name: "WS", pattern: /[ \t\r\n]+/, group: Lexer.SKIPPED }),
  };
  const all = [T.WS, T.LCurly, T.RCurly, T.LSquare, T.RSquare, T.Comma, T.Colon, T.True, T.False, T.Null, T.StringLit, T.NumberLit];
  const lexer = new Lexer(all);
  class P extends EmbeddedActionsParser {
    constructor() {
      super(all);
      const $ = this;
      $.RULE("value", () =>
        $.OR([
          { ALT: () => $.SUBRULE($.object) },
          { ALT: () => $.SUBRULE($.array) },
          { ALT: () => { const t = $.CONSUME(T.StringLit); return $.ACTION(() => JSON.parse(t.image)); } },
          { ALT: () => { const t = $.CONSUME(T.NumberLit); return $.ACTION(() => parseFloat(t.image)); } },
          { ALT: () => { $.CONSUME(T.True); return true; } },
          { ALT: () => { $.CONSUME(T.False); return false; } },
          { ALT: () => { $.CONSUME(T.Null); return null; } },
        ]));
      $.RULE("object", () => {
        const o = {};
        $.CONSUME(T.LCurly);
        $.MANY_SEP({ SEP: T.Comma, DEF: () => { const m = $.SUBRULE($.member); $.ACTION(() => setMember(o, m[0], m[1])); } });
        $.CONSUME(T.RCurly);
        return $.ACTION(() => o);
      });
      $.RULE("member", () => {
        const k = $.CONSUME(T.StringLit);
        $.CONSUME(T.Colon);
        const v = $.SUBRULE($.value);
        return $.ACTION(() => [JSON.parse(k.image), v]);
      });
      $.RULE("array", () => {
        const arr = [];
        $.CONSUME(T.LSquare);
        $.MANY_SEP({ SEP: T.Comma, DEF: () => { const v = $.SUBRULE2($.value); $.ACTION(() => arr.push(v)); } });
        $.CONSUME(T.RSquare);
        return $.ACTION(() => arr);
      });
      this.performSelfAnalysis();
    }
  }
  const parser = new P();
  return (t) => {
    const lexed = lexer.tokenize(t);
    if (lexed.errors.length) throw new Error("lex error");
    parser.input = lexed.tokens;
    const v = parser.value();
    if (parser.errors.length) throw new Error("parse error: " + parser.errors[0].message);
    return v;
  };
};

// Calls bench(workload, library, build) for each row, in this order.
export function jsonRows(bench) {
  for (const w of ["json", "scan"]) {
    bench(w, "JSON.parse", () => (t) => JSON.parse(t));
    bench(w, "hyperlark", () => {
      const p = hl(jsonGrammar, { parser: "lalr", maybe_placeholders: false, transformer: jsonValueT });
      return (t) => p.parse(t);
    });
    bench(w, "hyperlark-tree", () => {
      const p = hl(jsonGrammar, { parser: "lalr", maybe_placeholders: false });
      return (t) => walkJson(p.parse(t));
    });
  }
  bench("json", "hyperlark-earley", () => {
    const p = hl(jsonGrammar, { parser: "earley", maybe_placeholders: false });
    const tf = treeWalk(jsonValueT);
    return (t) => tf(p.parse(t));
  });
  bench("json", "peggy", peggyJson);
  bench("scan", "peggy", peggyJson);
  bench("json", "chevrotain", chevrotainJson);
  bench("scan", "chevrotain", chevrotainJson);
}
