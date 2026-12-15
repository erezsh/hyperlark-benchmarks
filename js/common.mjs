// What every JavaScript workload shares: the inputs, the Hyperlark package
// under test, and helpers that more than one workload uses.
import { readFileSync } from "node:fs";
import { fileURLToPath, pathToFileURL } from "node:url";
import path from "node:path";

export const HERE = path.dirname(fileURLToPath(import.meta.url));
export const ROOT = path.resolve(HERE, "..");
export const INPUTS = path.join(ROOT, "inputs");
export const GRAMMARS = path.join(INPUTS, "grammars");
export const read = (p) => readFileSync(p, "utf8");
export const EXPECTED = JSON.parse(read(path.join(INPUTS, "expected.json")));

export const hlDir = process.env.HYPERLARK_JS
  ? path.resolve(process.env.HYPERLARK_JS)
  : path.join(HERE, "node_modules/@hyperlark/hyperlark");
export const hlPackage = JSON.parse(read(path.join(hlDir, "package.json")));

// bench.mjs runs each library in a process of its own (`--library <name>`),
// and that process loads no other library. A row's library is its name up to
// the first hyphen: `hyperlark-tree` is Hyperlark's, `nearley-scannerless`
// nearley's.
const at = process.argv.indexOf("--library");
export const LIBRARY = at < 0 ? null : process.argv[at + 1];
export const libraryOf = (lib) => lib.split("-")[0];
// The module that `importer` loads, in the process of library `name` only.
export const load = async (name, importer) => (LIBRARY === name ? importer() : undefined);

const { Lark } = (await load("hyperlark", () => import(pathToFileURL(path.join(hlDir, "src/index.js")).href))) ?? {};
export const version = (name) => JSON.parse(read(path.join(HERE, "node_modules", name, "package.json"))).version;

// Assign one decoded JSON member. `o[k] = v` on the key "__proto__" sets the
// prototype instead, so the object would lose that member and differ from
// JSON.parse. Every library that assigns members one by one goes through here;
// `Object.fromEntries` defines them as own properties, which is safe already.
export const setMember = (o, k, v) => {
  if (k === "__proto__") {
    Object.defineProperty(o, k, { value: v, writable: true, enumerable: true, configurable: true });
  } else {
    o[k] = v;
  }
};

// Earley takes no embedded transformer: parse to a tree, then walk it bottom
// up. Each rule's callback gets its node's walked children, as a Transformer's
// method would, and tokens pass through. A plain recursive walk, not
// Hyperlark's `Transformer` class: in 0.1.0-beta.5 the class takes 17% longer
// than this walk on calc, and 24% longer on json.
export const treeWalk = (callbacks) => {
  const walk = (node) => {
    if (node === null || typeof node !== "object" || node.data === undefined) return node;
    const children = node.children.map(walk);
    return Object.hasOwn(callbacks, node.data) ? callbacks[node.data](children) : { data: node.data, children, meta: node.meta };
  };
  return walk;
};

// A walk for a tree that holds every parse (ambiguity: "explicit"), in which
// the parses share nodes. `visit(node, walk)` returns a node's result, and
// calls `walk` on its children. The walk keeps each result, so it visits a
// shared node once.
export const everyParseWalk = (visit) => (root) => {
  const results = new Map();
  const walk = (node) => {
    let result = results.get(node);
    if (result === undefined) results.set(node, (result = visit(node, walk)));
    return result;
  };
  return walk(root);
};

export const hl = (grammar, opts) => new Lark(grammar, opts);
