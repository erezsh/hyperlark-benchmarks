// What the workloads whose results are parse trees share (c_libs, atis_libs).
// Their files are in inputs/<name>/, written by tools/<name>.py: <name>.lark,
// and <name>.json, with the rules, the texts and each text's tokens as
// [terminal, text] pairs. A tree is [rule, child, ...] arrays with
// [terminal, text] at the leaves.
import { INPUTS, everyParseWalk, hl, load, read } from "./common.mjs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";

const nearleyMod = await load("nearley", () => import("nearley"));
const file = (name, ext) => read(path.join(INPUTS, name, `${name}.${ext}`));
export const treeData = (name) => JSON.parse(file(name, "json"));

// Whether `tree` is a parse of `text`: its root is the start symbol, each
// node and its children's symbols are a rule, and its leaves, read left to
// right, are the text's tokens.
export function treeChecker(data) {
  const ruleSet = new Set(Object.entries(data.rules).flatMap(([lhs, alts]) => alts.map((a) => [lhs, ...a].join(" "))));
  const tokensOf = new Map(data.texts);
  return (tree, text) => {
    const seen = [];
    const ok = (node) => {
      if (!Array.isArray(node) || node.length < 2 || typeof node[0] !== "string") return false;
      const [label, ...kids] = node;
      if (kids.length === 1 && typeof kids[0] === "string") {
        seen.push([label, kids[0]]);
        return !Object.hasOwn(data.rules, label);
      }
      return kids.every((k) => Array.isArray(k) && k.length > 0) &&
        ruleSet.has([label, ...kids.map((k) => k[0])].join(" ")) && kids.every(ok);
    };
    return Array.isArray(tree) && tree[0] === data.start && ok(tree) && isDeepStrictEqual(seen, tokensOf.get(text));
  };
}

// Hyperlark's Earley with the `basic` lexer, and the one parse of a text that
// it chooses: the default, ambiguity: "resolve", leaves one.
export function hyperlarkChosen(name) {
  const p = hl(file(name, "lark"), { parser: "earley", lexer: "basic" });
  const lists = (node) =>
    node.data === undefined ? [node.type, String(node.value)] : [node.data, ...node.children.map(lists)];
  return (t) => lists(p.parse(t));
}

// The same parser, and every parse of a text. With ambiguity: "explicit" the
// parses share one tree, in which an `_ambig` node holds the alternatives at
// one point. A node becomes the array of its parses: one for each way to take
// a parse of each child.
export function hyperlarkEvery(name) {
  const p = hl(file(name, "lark"), { parser: "earley", lexer: "basic", ambiguity: "explicit" });
  const every = everyParseWalk((node, walk) => {
    if (node.data === undefined) return [[node.type, String(node.value)]];
    const children = node.children.map((child) => walk(child));
    return node.data === "_ambig" ? children.flat() : product([[node.data], ...children]);
  });
  return (t) => every(p.parse(t));
}

// Every way to take one item of each list, as an array, in the order of
// Python's itertools.product. Each array is built once.
function product(lists, at = 0, taken = [], out = []) {
  if (at === lists.length) out.push([...taken]);
  else for (const item of lists[at]) {
    taken[at] = item;
    product(lists, at + 1, taken, out);
  }
  return out;
}

// nearley on the tokens of `lexer`, and every parse of a text: each rule's
// postprocessor builds its node's array. nearley has no way to choose one
// parse.
export function nearleyEvery(data, lexer) {
  const { Rule, Grammar, Parser } = nearleyMod.default ?? nearleyMod;
  const leaf = (x) => (Array.isArray(x) ? x : [x.type, x.value]);
  const rules = Object.entries(data.rules).flatMap(([lhs, alts]) =>
    alts.map((a) => new Rule(
      lhs,
      a.map((s) => (Object.hasOwn(data.rules, s) ? s : { type: s })),
      (d) => [lhs, ...d.map(leaf)],
    )));
  const grammar = new Grammar(rules, data.start);
  grammar.lexer = lexer;
  return (t) => {
    const p = new Parser(grammar);
    p.feed(t);
    return p.results;
  };
}

// The same, and the first parse.
export function nearleyFirst(data, lexer) {
  const every = nearleyEvery(data, lexer);
  return (t) => every(t)[0];
}
