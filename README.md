# Hyperlark benchmarks

This repository times Hyperlark's released packages against other parsers in
Python, JavaScript (WASM) and Rust. Every library in a leg parses the same
input bytes, and every library's output is checked before it is timed.

Hyperlark is a Rust reimplementation of the Lark parsing toolkit. The packages
under test are pinned in the lock files:

| Leg | Package | Version |
|---|---|---|
| Python | PyPI `hyperlark` | 0.1.0b5 |
| JavaScript | npm `@hyperlark/hyperlark` | 0.1.0-beta.5 |
| Rust | crates.io `hyperlark` | 0.1.0-beta.5 |
| Rust, built from Hyperlark Source | a Hyperlark Source checkout | v0.1.0-beta.5 (the checkout's tag) |

Lark is installed from a commit on its `master` branch, 70bc2f7, and not
from its latest release, 1.3.1. `master` has a faster Earley parser that is
not in a release yet: on the C workload, Lark's Earley parser takes about a
third of the time it takes in 1.3.1, and on both ATIS workloads about a
twentieth. Lark's other rows are about the same on both. The results record
Lark's version as `master at 70bc2f7`, because the version string at that
commit still reads 1.3.1.

## Requirements

- Linux on x86_64 or aarch64, with glibc 2.17 or later. The `rust` leg
  records the Linux glibc prebuilt crate as the one that it linked, so it
  stops on any other target. The Python and JavaScript legs have been run
  on Linux only.
- `uv` 0.10.0 or later. The Python leg uses CPython 3.14 with the GIL
  (`python/.python-version` says `3.14+gil`), and uv before 0.9.8 doesn't
  pick it. Before 0.10.0, `uv lock --upgrade-package` (a step in
  [Publishing results](#publishing-results)) also changes packages other
  than the one it names. The Python leg uses uv's own CPython builds
  (`python-preference = "only-managed"` in `python/pyproject.toml`).
  lark-cython publishes no wheel for CPython 3.14, so uv builds it from
  source. That needs CPython's C headers, which uv's builds include.
- Node 22 or later.
- `rustup`. `rust/rust-toolchain.toml` pins Rust 1.96.0.
- A C compiler, for tree-sitter and lark-cython.
- `python3` and `sha256sum`, for the tools.
- `git`, which uv uses to fetch Lark.
- Network access to PyPI, the npm registry, crates.io,
  static.rust-lang.org, GitHub, www.quut.com and
  raw.githubusercontent.com. uv fetches Lark from GitHub, and downloads its
  CPython unless it already has it. Recent uv versions try
  releases.astral.sh first for CPython, and fall back to GitHub when they
  can't reach that host. `tools/c.py` fetches the C grammar from
  www.quut.com, and `tools/atis.py` fetches ATIS from
  raw.githubusercontent.com.
- About 400 MB of disk in the checkout, and about 500 MB more for Rust
  1.96.0 if rustup doesn't have it yet. A run of every leg takes about 8
  minutes, and a first run takes longer, because it downloads and builds.

## Running

```sh
./run.sh                  # every leg: python, js, rust, rust-source
./run.sh python js rust   # some legs
```

The `rust-source` leg needs `HYPERLARK_SOURCE`, which
[Timing another Hyperlark build](#timing-another-hyperlark-build)
describes. Without it, name the other legs.

Each leg installs exactly what its lock file names: `python/uv.lock`,
`js/package-lock.json`, `rust/Cargo.lock`. A run first deletes the previous
run's files, then writes to `results/`:

- `machine.json`: CPU, cores, memory, OS, kernel, the load average at the
  run's start and end, and whether the harness changed during the run
  (`harness_changed`: `run.sh` compares its state before each leg and at the
  end with its state at the start).
- `python.json`, `js.json`, `rust.json`, `rust-source.json`: the results
  of each leg, in the format that [Leg files](#leg-files) describes.
- `REPORT.md`: tables that `tools/report.py` generates from the JSON.

A leg that fails doesn't stop the others. The report covers the legs that
finished, and `run.sh` exits non-zero.

## How the results are checked

1. **The inputs are unchanged.** `run.sh` first checks every input file
   against `inputs/SHA256SUMS`.
2. **The expected answers come from no parser under test.**
   `inputs/expected.json` holds the answer that each workload must produce.
   `tools/expected.py` computes it: JSON through Python's standard `json`
   module, calc through a small evaluator in that file. For the ambiguous
   workloads it enumerates every way to bracket each line. The number of
   parses of each ATIS sentence is published with the grammar. `run.sh` runs
   `tools/expected.py --check`, which fails if the file is out of date.
   `json_large.json` repeats a key in 7 objects, and the JSON digest counts
   every member, repeated keys included.
3. **A library's output must match before it is timed.** Numbers must
   match exactly, bit for bit (NaN matches NaN).
   - Python: the JSON digest (the sum of every number, each truncated to an
     integer) and every calc answer. In the build table, Hyperlark, Lark
     and lark-cython must build the same trees.
   - JavaScript: the JSON value must deep-equal the value from `JSON.parse`,
     and every calc answer must match.
   - Rust: every library must build the JSON value that serde_json reads,
     its digest must match, and every calc answer must match. serde_json
     is not timed. Its value keeps every object member in source order,
     repeated keys included, as every library's value does.
   - The ambiguous workloads, in every leg: in `ambig`, the sorted values
     of all the parses of each line must match the reference. In
     `ambig_resolve`, each library returns one parse per line. That parse
     must be one of the line's parses. Its numbers and operators, read left
     to right, must be the line's own. The parser chooses which of the
     line's parses to return, so no reference names it. Hyperlark
     0.1.0-beta.5 and Lark choose the same parse on every line.
   - The C workload, in every leg: in `c`, each library returns the one
     parse that it chooses for each declaration. That parse must be a
     parse of the declaration under the grammar: its root is the start
     symbol, each node and its children's symbols are a rule, and its
     tokens, read left to right, are the declaration's tokens.
   - The ATIS workloads, in every leg: in `atis`, the result is every parse
     of each sentence, one tree for each parse. There must be as many
     trees as the number published for the sentence, no two trees may be
     the same, and each tree must be a parse of the sentence under the
     grammar, by the same rules as in `c`. In `atis_resolve`, each library
     returns the one parse that it chooses for each sentence, and that
     tree must be a parse of the sentence in the same way.

   A library that fails the check or raises an error is not timed. It is
   listed under `failed` in its leg's JSON and in the report, and `run.sh`
   exits non-zero. A library's process can also fail as a whole: it exits
   with an error (a Rust panic, for example), it cannot be started, or it
   prints something other than its rows. Then all of that library's rows
   are dropped and the library gets one entry under `failed`. `run.sh`
   exits non-zero as before, and the leg goes on to the next library.
4. **The code that runs is the released code.** The lock files pin each
   package by hash: `uv.lock` records the sha256 of each wheel or source
   archive from PyPI (lark-cython comes as a source archive),
   `package-lock.json` each package's npm integrity hash, and `Cargo.lock`
   each crate's checksum. The installers verify them. Lark is the exception:
   `python/pyproject.toml` asks for its `master` branch, and `uv.lock` pins
   it to a git commit, 70bc2f7, not to the hash of a file from PyPI. uv
   checks Lark out at that commit. To move to a later commit, run
   `uv lock --upgrade-package lark` in `python/`.

## Method

- Each parser is built once, outside the timed loop.
- The timed loop does warm-up runs, then records the best of N runs. Python
  and JavaScript do 25 runs after 5 warm-up runs. Rust does 50 after 10. The
  median is recorded too, as `median_s`.
- `c`, `atis` and `atis_resolve` take seconds a run for some libraries, so
  every leg times them with 5 runs after 1 warm-up run. The legs record this
  in their method as `slow_workloads`, `slow_warmup` and `slow_runs`.
- JavaScript: the timed loop keeps the value that each parse returns in a
  variable, and does not read it. Keeping the value is enough to stop an
  engine from skipping the work of building it. Reading the whole value
  back adds the same time to every row in a table, which narrows the
  ratios between rows.
- Each library is timed in a process of its own, which loads no other
  library. The one exception is lark-cython: it is a plugin for Lark, so
  its process loads Lark too. Python and JavaScript start one interpreter
  per library, and Rust builds one binary per library. A library's own rows
  share its process, as they would in one program. Sharing a process with
  another library can change a library's time: in a single Rust binary,
  building Hyperlark from source doubled pest's JSON time, though pest's
  code had not changed.
- Python: the harness collects garbage before each measurement, so no row
  pays for garbage that earlier rows left behind.
- Rust: the harness is built with `lto = true` and `codegen-units = 1`.
  Hyperlark's prebuilt core comes already compiled.
- Python also times building an LALR parser, Hyperlark against Lark and
  lark-cython, on four grammars (json, calc, escaped, python). lark-cython
  takes no postlex, so it has no row for python, whose grammar needs an
  Indenter. For each grammar and library it builds 1 warm-up parser and
  then 5 new parsers. It times each new parser three ways: its construction
  (`construct`), its first pass over the input (`first_parse`), and the
  two together (`first_use`). All three are measured on that same parser.
  Each metric's figure is the best of the 5. For json, escaped and python,
  that first pass is one parse. The calc input has one expression per line,
  so its first pass is 72 parses, one per line. Both libraries build their
  lexers' scanners during the first parse of that pass. The best
  construction and the best first pass can come from different parsers.
  Their sum is then lower than what any single new parser cost. `first_use`
  is what one new parser costs up to the end of its first pass over the
  input. These parsers are warm: their process has already built the warm-up
  parser. The harness also times cold builds. For each grammar and library
  it starts 1 warm-up process and then 5 new processes. Each process builds
  one parser, the first of that process, and makes its first pass.
  The harness times that parser the same three ways: `cold_construct`,
  `cold_first_parse` and `cold_first_use`. The process imports the library
  and reads the grammar and the input before the timing starts, so the
  import is not in these figures. Each cold figure is the best of the 5
  processes. Every parse in these rows builds the whole tree. Lark's
  `parse()` does. Hyperlark's `parse()` returns a tree that builds its nodes
  as they are read, so the harness calls `parse_eager()` instead.
- In `ambig`, the libraries return a line's parses in three forms.
  Hyperlark, Lark and parglare return a shared form: one tree or forest for
  a line, in which a node holds the alternatives at one point (`_ambig` in
  Hyperlark and Lark, `Parent` in parglare). The transformer, walk, fold or
  visitor combines the alternatives' values. The parses share parts of that
  tree or forest. In Python, the transformer for Hyperlark and Lark goes
  below a shared node only once. It still calls the callback of a shared
  node once for each parent of that node. The JavaScript walk visits a
  shared node once, and parglare's visitor computes it once. In Rust,
  Hyperlark's fold goes over a shared part again for each path that leads to
  it. NLTK, bnf and rustemo give one tree for each parse, 13,818 trees over
  the 12 lines, and the harness builds the value of each tree. nearley gives
  no trees. Its postprocessors, which are functions that the harness's
  grammar attaches to each rule, build the value of each parse during the
  parse, so `results` holds the 13,818 values. When several parses share a
  part, nearley builds the value of that part once and reuses it.
- In `atis`, every library ends with the same 4,725 trees. Hyperlark and Lark
  return one shared tree that holds all the parses of a sentence, and the
  transformer, walk or fold builds the tree of each parse from it. NLTK and
  bnf yield one tree for each parse, and the harness builds its own form of
  each. nearley's postprocessors build the trees during the parse. In Python
  and JavaScript, the trees that the transformer, the walk and nearley build
  can share their common parts. In Rust, each tree owns all its nodes. As in
  `ambig`, Hyperlark's fold goes over a shared part again for each path that
  leads to it.
- A run measures one machine, and milliseconds differ between machines.
  Compare rows within a table.

## Inputs

| File | Contents |
|---|---|
| `json_large.json` | 134 KB. 240 generated values, nested up to three deep, so structure does most of the work. |
| `calc_large.txt` | 85 KB. 720 arithmetic expressions, one parse per line. |
| `json_scan.json` | 1 MB. 430 strings of about 2.5 KB each, so the lexer does most of the work. JavaScript leg only. |
| `json_medium.json`, `calc_medium.txt`, `escaped_medium.txt`, `python_medium.py` | The inputs for the Python build table. |
| `ambig.txt` | 12 lines of sums and products of single digits, with 4 to 9 operators. `ambig.lark` gives the operators no precedence and no associativity, so a line with n operators has Catalan(n) parses, 13,818 in all. Every leg. |
| `tree_sitter_lexer.i` | 44 KB, 1,219 lines. tree-sitter 0.24.7's `lib/src/lexer.c`, preprocessed. It is the input of `c`, which [The C workload](#the-c-workload) describes. Every leg. |
| `grammars/` | `json.lark`, `calc.lark`, `escaped.lark`, `python.lark`, `ambig.lark`. `tools/c.py` derives the C grammar files under `inputs/c/` at run time, and `tools/atis.py` writes the ATIS grammar files under `inputs/atis/` (see [The ATIS workloads](#the-atis-workloads)). |

Every library's calc grammar accepts the whole language of `calc.lark`:
numbers in the forms of Lark's `common.NUMBER` (`1`, `1.`, `1.5` and `.5`,
each with an optional exponent), unary minus, and an assignment
`NAME = sum`. The input uses only part of that language: integers, names,
`+ - * /` and parentheses.

### The C workload

`c` reads C with no symbol table, so a typedef name is an
identifier. The grammar is then ambiguous wherever only the symbol table
could tell a type from a variable: `a * b;` declares `b` or multiplies,
`f(x);` declares `x` or calls `f`, and `(a) - b` casts or subtracts.

The grammar is Jutta Degener's yacc grammar for C11
(https://www.quut.com/c/ANSI-C-grammar-y-2011.html), which goes back to
Jeff Lee's of 1985. It has no license, so the repository carries no copy of
it: `tools/c.py` fetches the page and checks it against a fixed sha256.
`run.sh` runs `tools/c.py` before the legs. It writes the grammar in each
library's form under `inputs/c/`, and also
`rust/src/bin/rustemo/c_parse.rustemo`, which rustemo's `build.rs`
generates a parser from. Git ignores both.

Three changes make the grammar read typedef names as identifiers:

- `TYPEDEF_NAME` becomes `IDENTIFIER`.
- `ENUMERATION_CONSTANT` goes, because an enumeration constant is already
  an identifier in an expression.
- The type specifiers keep C11's constraint (6.7.2p2) that a typedef name
  is the only type specifier in its list, and that a list has at least one
  type specifier. Without that constraint, `T x;` would also read as two type
  names that declare nothing, and one struct declaration alone would have
  2^31 parses.

The result has 282 rules over 81 nonterminals.

The input was preprocessed with
`gcc -E -P -undef -nostdinc -D'__attribute__(x)='`, with an empty file for
each system header that it includes, so names such as `uint32_t` and `bool`
stay identifiers. `tools/c.py` splits it into its 337 top-level
declarations (8,553 tokens): a function definition ends at the `}` that
closes its body, and anything else ends at a `;` outside braces. Each
declaration is parsed on its own. 321 have one parse, and 16 have 2 to 8.

### The ATIS workloads

ATIS is a grammar of English questions about flights. It was extracted from
a treebank of the DARPA ATIS3 training sentences (grammar courtesy of George
Heidorn and Eric Ringger, Microsoft Research). Robert C. Moore used it to
compare parsers in "Improved Left-Corner Chart Parsing for Large Context-Free
Grammars" (IWPT 2000). The original files
(https://users.sussex.ac.uk/~johnca/cfg-resources/) state no license. Peter
Ljunglöf slightly adapted them for NLTK's `large_grammars` data package. The
package's `atis.cfg` says that the license "is (probably) similar to"
CC BY-NC-SA 3.0 (https://creativecommons.org/licenses/by-nc-sa/3.0/), "since
it was published for parser comparison use".

The harness treats that license as the terms of ATIS. It uses ATIS only to
compare parsers, and the repository carries no copy of it. `tools/atis.py`
fetches NLTK's package at run time and checks it against a fixed sha256.
`run.sh` runs `tools/atis.py` before the legs, and the script writes the
grammar in each library's form under `inputs/atis/`, which git ignores. It
also writes `inputs/atis/NOTICE`, which holds NLTK's own notices and says
what the script changed.

The grammar has 4,592 rules over 192 nonterminals, and a lexicon of 925 words
in 357 categories. Every word is in exactly one category, and no rule outside
the lexicon names a word, so the categories are the grammar's terminals, and
each word is a token of its category.

The test sentences are a random sample of the ATIS3 development test set,
each listed with its number of parses. 28 of the 98 have no parse, and the
harness takes the first 10 that have one. They are 10 to 22 tokens long,
counting the final period, and have 1 to 2,085 parses each, 4,725 in all.

## How each library reaches the result

The comparator versions are the ones pinned in the lock files.

### Python

On the JSON workload, every Python library computes only a digest: the sum
of every number, each truncated to an integer. No Python library builds
the JSON value (no dicts, no lists, no unescaped strings), where
JavaScript and Rust build the whole value; on calc, every leg computes
each line's number.

| Library | Route to the result |
|---|---|
| Hyperlark LALR, Lark LALR | A transformer passed to `Lark(..., parser="lalr", transformer=...)` computes the result during the parse. No tree is built. |
| lark-cython 0.0.17 | Lark's LALR with lark-cython's parser and lexer (a plugin). The same transformer runs during the parse. It reads each number token's `value`, because lark-cython's tokens are not `str`. |
| Hyperlark Earley, Lark Earley | Parse to a tree, then the same transformer. |
| Hyperlark Earley, Lark Earley, `ambig` | Earley with each library's default lexer and `ambiguity="explicit"`, which keeps every parse under `_ambig` nodes. Then `Transformer_InPlaceRecursive`, from each library's `visitors` module, turns each `_ambig` node into the values of its parses. It replaces each node's children with their results, so it goes only once below a node that several parses share. |
| Hyperlark Earley, Lark Earley, `ambig_resolve` | Earley with each library's default lexer and the default `ambiguity="resolve"`, which keeps one parse. Then a transformer that returns that parse as nested `[operator, left, right]` lists. |
| Hyperlark Earley, Lark Earley, `c` | Earley with the `basic` lexer and the default `ambiguity="resolve"`. A transformer returns the parse as nested `[rule, child, ...]` lists, with `[terminal, text]` at the leaves. |
| Hyperlark Earley, Lark Earley, `atis` | Earley with the `basic` lexer, which finds each word's category, and `ambiguity="explicit"`, which keeps every parse under `_ambig` nodes. The transformer is `Transformer_InPlaceRecursive`, as in `ambig`. It turns each node into the list of its parses: a rule's node has one for each way to choose a parse of each child, and an `_ambig` node has those of all its alternatives. |
| Hyperlark Earley, Lark Earley, `atis_resolve` | As in `c`. |
| sly 0.5 | LALR reduce actions. |
| parsimonious 0.11.0 | A PEG tree, then a plain walk. |
| parglare 0.22.0 | GLR. A parse returns a forest, in which a `Parent` node holds the alternatives at one point. In `ambig`, parglare's own `visitor` combines the values of each node's alternatives, as the `_ambig` transformer does for Hyperlark and Lark. The `visitor` computes each node of the forest only once. In `ambig_resolve`, the grammar's actions run over the first tree. |
| parglare, `c` | GLR, on a list of tokens that the harness's regular expression finds in the timed loop. Each terminal's recognizer takes the next token if it is that terminal. parglare's own lexer tries only the tokens that the parser expects at a point, so after `(length)` read as a cast it takes `&&` as two `&`, where C's lexer takes the longest token wherever it is. Actions build the lists over the forest's first tree. It has no ATIS rows, because its GLR tables for ATIS did not finish building in ten minutes. |
| spark-parser 1.9.0, `ambig_resolve` | Earley, on the tokens of its own scanner. It chooses one parse itself: among the rules that complete at the same point, it takes the one with the shorter right-hand side, and then the one whose rule method's name sorts first. The rule methods build the `[operator, left, right]` lists. It returns one parse only, so it has no `ambig` row. |
| spark-parser, `c` | Earley, on the tokens that the same regular expression finds in the timed loop. It chooses one parse by its own rule, as in `ambig_resolve`. |
| spark-parser, `atis_resolve` | As in `c`, except that the harness finds the tokens by looking up each word's category. It returns one parse only, so it has no `atis` row. |
| NLTK 3.10.4 | `EarleyChartParser`. The terminals of an NLTK grammar are whole tokens, so the harness splits each line with a regular expression and passes `INT` for each number. The parser yields every tree, and the walk reads the numbers back from the line. In `ambig`, the walk computes the value of each tree. In `ambig_resolve`, it takes the first tree. |
| NLTK, `c` | `EarleyChartParser`, on the terminal names of the tokens that the same regular expression finds in the timed loop. The harness takes the first tree that the parser yields. |
| NLTK, `atis` and `atis_resolve` | As in `c`, but on the category of each word, which the harness looks up in the timed loop. In `atis`, the harness takes every tree. |

### JavaScript
| Library | Route to the result |
|---|---|
| Hyperlark LALR | A transformer passed to `Lark`. |
| `hyperlark-tree` | Parse to a tree, then a plain walk. |
| Hyperlark Earley | Parse to a tree, then a plain recursive walk that calls a `Transformer`'s callbacks. In 0.1.0-beta.5, Hyperlark's `Transformer` class takes 17% longer than the plain walk on calc and 24% longer on json. |
| `hyperlark-earley-basic` | The same, with the `basic` lexer. This is the like-for-like row against `nearley`. |
| `hyperlark-earley-complete` | The same, with the `dynamic_complete` lexer. This is the like-for-like row against `nearley-scannerless`. |
| peggy 4.2.0, chevrotain 11.2.0 | Grammar actions. |
| nearley 2.20.1 | Postprocessors, on the tokens of a small lexer. |
| `nearley-scannerless` | The same on characters, with no lexer, so it considers every way to split the input. |
| Hyperlark, `ambig` | Earley with the `basic` lexer and `ambiguity: "explicit"`, which keeps every parse under `_ambig` nodes. The walk turns each `_ambig` node into the values of its parses. It keeps each node's result in a `Map`, so a node that several parses share is visited only once. The walk is the harness's own, because Hyperlark's JavaScript package has no class that does this. |
| nearley, `ambig` | Every parse in `results`. Postprocessors build each one, on the tokens of a small lexer. |
| Hyperlark, `ambig_resolve` | Earley with the `basic` lexer and the default `ambiguity: "resolve"`, which keeps one parse. The walk returns that parse as nested `[operator, left, right]` arrays. |
| nearley, `ambig_resolve` | nearley has no way to keep only one parse: `results` holds every parse, and the harness takes the first. Postprocessors build each parse as arrays, on the tokens of a small lexer. |
| lezer (`@lezer/lr` 1.4.13), `ambig_resolve` | LR. It splits into parallel parses (GLR) only at the grammar's `~` markers, and it keeps only a few of them, so it returns one parse, which it chooses. A cursor walk turns the tree into `[operator, left, right]` arrays. The harness builds the parser from a grammar string when it starts, with `@lezer/generator` 1.8.1. It returns one parse only, so it has no `ambig` row. |
| Hyperlark, `c` | Earley with the `basic` lexer and the default `ambiguity: "resolve"`. A walk returns the parse as nested arrays, in the form of Python's lists. |
| nearley, `c` | On the tokens of a lexer that is built from the same terminals and takes the longest token. Postprocessors build each parse as arrays, and the harness takes the first, as in `ambig_resolve`. |
| Hyperlark, `atis` | Earley with the `basic` lexer, which finds each word's category, and `ambiguity: "explicit"`, which keeps every parse under `_ambig` nodes. The walk turns each node into the array of its parses: a rule's node has one for each way to choose a parse of each child, and an `_ambig` node has those of all its alternatives. It keeps each node's result in a `Map`, as in `ambig`. |
| Hyperlark, `atis_resolve` | As in `c`. |
| nearley, `atis` and `atis_resolve` | On the tokens of a lexer that looks up each word's category. Postprocessors build each parse as arrays. `atis` takes every parse in `results`. `atis_resolve` takes the first, but nearley always builds every parse. |
| `JSON.parse` | Native. It is there for scale. |

lezer has no C or ATIS rows: it would need every conflict of those grammars
marked by hand.

### Rust
| Library | Route to the result |
|---|---|
| Hyperlark | `parse_sink` computes the result during the parse. No tree is built. |
| `hyperlark-tree`, Hyperlark Earley | Parse to a tree, then fold it. Both rows use the same fold. |
| nom 7.1.3 | Combinators that build the value. |
| chumsky 0.9.3 | A typed value. |
| pest 2.8.7, tree-sitter 0.24.7 | A CST, then a walk. |
| lalrpop 0.22.2 | Reduce actions, with its built-in lexer (`lalrpop-builtin-lexer`) or a logos 0.14.4 lexer (`lalrpop-logos-lexer`). |
| Hyperlark, `ambig` | Earley with `LexerSpec::Basic` and `Ambiguity::Explicit`, which keeps every parse under `_ambig` nodes. A fold turns each `_ambig` node into the values of its parses. |
| Hyperlark, `ambig_resolve` | Earley with `LexerSpec::Basic` and `Ambiguity::Resolve`, which keeps one parse. A fold returns that parse as an `Expr`. |
| bnf 0.6.0 | Earley on characters, with no lexer, so its grammar spells out the digits and the blanks. `parse_input` returns an iterator over every parse tree. In `ambig`, the harness computes the value of each tree. In `ambig_resolve`, it takes the first tree. |
| rustemo 0.9.1 | A GLR parser that `build.rs` generates from the grammar. A parse returns a forest. In `ambig`, the grammar's actions build the value of each tree. In `ambig_resolve`, they build the bracketing of the first tree. |
| tree-sitter, `ambig_resolve` | The grammar is the harness's own (`rust/src/bin/tree-sitter/ambig_grammar/grammar.js`). tree-sitter-cli 0.24.7 generated its `parser.c`, which is checked in, and `build.rs` compiles it. The grammar declares its conflicts, so the parser splits into parallel parses (GLR) at them and returns one parse, which it chooses. A walk over the tree builds an `Expr`. It returns one parse only, so it has no `ambig` row. |
| santiago 1.3.1, `ambig_resolve` | Earley, on the tokens of its own lexer. Its `grammar!` macro builds the grammar at run time, with no code generation. A parse returns its parse trees as a list, each built in full, and the harness takes the first. `as_abstract_syntax_tree` runs the grammar's actions over that tree. It has no `ambig` row, because santiago 1.3.1 returns only some of the parses of a longer line (32 of the 42 parses of one line with 5 operators, 2,862 of the 4,862 of one with 9), so its values fail the check. |
| Hyperlark, `c` | Earley with `LexerSpec::Basic` and `Ambiguity::Resolve`. A fold builds the tree. |
| bnf, `c` | bnf reads characters, so it reads each declaration as its tokens' terminal names, each with a blank after it (`c.bnf`). The harness's scanner (regex-automata) finds the tokens in the timed loop. The harness takes the first tree. |
| rustemo, `c` | `build.rs` generates a GLR parser from `c_parse.rustemo`, which builds rustemo's generic tree. rustemo's own lexer tries only the tokens that the parser expects, so it would read `int64_t` as `int`. The harness gives it a custom lexer that takes the longest token at each point. It builds the forest's first tree. |
| santiago, `c` | Built at run time from `c.json`, with santiago's lexer and grammar builders. Each terminal has a rule of its own, since a santiago production names either rules only or lexemes only. |
| Hyperlark, `atis` | Earley with `LexerSpec::Basic`, which finds each word's category, and `Ambiguity::Explicit`, which keeps every parse under `_ambig` nodes. A fold turns each node into the list of its parses: a rule's node has one for each way to choose a parse of each child, and an `_ambig` node has those of all its alternatives. |
| Hyperlark, `atis_resolve` | As in `c`. |
| bnf, `atis` and `atis_resolve` | As in `c`, but with `atis.bnf` and on the category of each word, which the harness looks up in the timed loop. In `atis`, the harness takes every tree. |
| santiago, `atis_resolve` | As in `c`, built from `atis.json`. santiago's lexer finds each word's category. It has no `atis` row, for the same reason that it has no `ambig` row: it returns only some of the parses of 8 of the 10 sentences, 1,126 of the 2,085 of the first. |

tree-sitter has no C or ATIS rows: it would need every conflict of those
grammars declared by hand. rustemo has no ATIS rows: its GLR tables for ATIS
did not finish building in twenty minutes.

### Rust, built from Hyperlark Source

The `rust-source` leg builds the same Rust harness with the `hyperlark`
crate's `source` feature, from a Hyperlark Source checkout. Hyperlark
Source comes with a license, so not every reader can run this leg. The leg
times only Hyperlark's rows. The other libraries' binaries are built from
the same code in both legs, but this leg does not time them. The `rust`
leg's figures stand for them.

| Library | Route to the result |
|---|---|
| Hyperlark | As in Rust, built from source. |
| `hyperlark-tree` | As in Rust, built from source. |
| Hyperlark Earley | As in Rust, built from source. |
| Hyperlark, `ambig`, `ambig_resolve`, `c`, `atis` and `atis_resolve` | As in Rust, built from source. |
| `hyperlark-core-fold`\* | hyperlark-core's `parse_fold` with an `RpnFold`. Its sink dispatches on token and rule ids, which it finds from their names once, and it keeps its own value stack. In a source build, the public `parse_sink` takes the same route, but it looks up each token's and rule's name and calls the `Sink` with that name. |

\* This row uses API that the public `hyperlark` crate doesn't have.

Earley has no hyperlark-core row, because the core's reduce-time route for
Earley (`parse_with_hook`) hands values over as the core's `NodeValue`, not
as the caller's own type.

## Timing another Hyperlark build

`run.sh` reads these environment variables:

| Variable | Effect |
|---|---|
| `RESULTS=<dir>` | Write results there instead of `results/`. Inside the harness's own git checkout, the directory must be one that git ignores, such as one under `results/`. `run.sh` refuses any other, because the run's own files would count as a change to the harness. A directory outside the checkout is fine. |
| `HYPERLARK_WHEEL=<file>` | Python: install this wheel in place of the locked release (in `python/.venv-wheel`). |
| `HYPERLARK_JS=<dir>` | JavaScript: import this package directory in place of the locked release. |
| `HYPERLARK_CRATES=<dir>` | Rust: a directory of unpacked crate packages, one `<name>-<version>/` directory per crate (`hyperlark`, `hyperlark-types` and the `hyperlark-prebuilt-*` crates), used in place of crates.io. |
| `HYPERLARK_SOURCE=<dir>` | The `rust-source` leg: a Hyperlark Source checkout, built with the crate's `source` feature. The leg uses its `crates/hyperlark` and `crates/hyperlark-types` in place of crates.io, and its `crates/hyperlark-core` too. Hyperlark Source comes with a license. The `rust` leg ignores this variable. |

To compare two sets of runs:

```sh
tools/compare.py --base A1 A2 ... --new B1 B2 ... [--limit 1.10]
```

Each argument is a results directory. Before it compares anything, the tool
stops if a directory holds no leg file (`python.json`, `js.json`,
`rust.json`, `rust-source.json`). It also stops if the runs on one side don't all hold the same
cells. A cell is one row: a leg, a workload, a metric and a library. That
covers a missing leg file too, since its rows are missing. A run without a
cell would otherwise leave that cell to the side's other runs. When it
stops, it also lists the failed checks it found so far. Each cell takes its
best time over its side's runs. The tool prints new/base for each cell. It
exits non-zero if a Hyperlark cell is slower than the limit, if one side
lacks a Hyperlark cell that the other has, or if any run on either side
lists a library under `failed`. A busy machine slows a whole run, so
alternate the two builds and run each several times.

## Leg files

Every leg writes its file in the same format:

| Field | Contents |
|---|---|
| `schema` | `1` |
| `harness_commit`, `harness_dirty` | The commit of this repository that the run was made at, and whether the tree had changes. Both are null outside a git checkout of this repository. |
| `hyperlark` | `[{name, version, from}]`, one entry per Hyperlark package that the leg loaded (for `rust-source`, `hyperlark-core` too). `from` is where the package came from, as the leg observes it: its registry (`pypi`, `npm`, `crates.io`), and otherwise the file, directory or source that the leg found. For `rust-source`, `from` is `Hyperlark Source ` followed by what `git describe --tags --always --dirty` prints in the checkout (`Hyperlark Source v0.1.0-beta.4` at the tag). |
| `versions` | The other libraries' versions. |
| `runtime` | The interpreter or compiler. |
| `method` | The counts of warm-up and timed runs. |
| `failed` | One entry per workload and library that raised an error, or whose output failed the check against the reference. A library whose process failed as a whole has one entry, which names the library and no workload. In Python's build table the entry is per input, and the check is that every library in that table builds the same trees. |
| `rows` | One row per timed cell: `{workload, lib, metric, bytes, targets, best_s, median_s, samples_s}`, where `samples_s` holds the time of every timed run. Of these three times, a publication's merged files keep only `best_s`. |

`metric` is `parse`, `construct`, `first_parse`, `first_use`, `cold_construct`,
`cold_first_parse` or `cold_first_use`. Python's
build table has its own inputs, and each of them is a workload of its own:
`json_medium`, `calc_medium`, `escaped_medium` and `python_medium`. A table
is one leg's rows for one workload and metric.

## Publishing results

A publication is a set of runs that `tools/publish.py` has checked,
committed under `published/<tag>/` and tagged. The tag names the Hyperlark
release that was measured, as in `v0.1.0-beta.4`. A later publication of
the same release adds `-2`, `-3` and so on to the tag. The README at a
publication's tag describes how that publication was measured.
`v0.1.0-beta.4` was measured with every library of a leg in one process.

```
published/<tag>/
  publication.json     schema, tag, date, the legs it requires
  machine.json         the machine, without the load
  python.json          merged over the runs: each cell's best time
  js.json
  REPORT.md
  runs/1/ runs/2/ runs/3/
                       each run's machine.json and the required legs'
                       files, as run.sh wrote them
```

To publish a release:

1. Set Hyperlark's version in `python/pyproject.toml` and `rust/Cargo.toml`,
   and move `exclude-newer` in `python/pyproject.toml` past the release
   date. Then update the lock files, changing only Hyperlark's entries
   (`cargo fetch` changes only the entries that the new version needs),
   update this README's version table, commit, and push, so that the
   publication commit in step 3 can be pushed on top:

   ```sh
   (cd python && uv lock --upgrade-package hyperlark)
   (cd js && npm install --save-exact @hyperlark/hyperlark@<version>)
   (cd rust && cargo fetch)
   ```

2. On a quiet machine on AC power, run every leg three times. A laptop on
   battery varies more. Set `HYPERLARK_SOURCE` to a Hyperlark Source
   checkout at the release's tag, with no changes:

   ```sh
   export HYPERLARK_SOURCE=<dir>
   for n in 1 2 3; do RESULTS=results/run-$n ./run.sh; done
   ```

3. Run `tools/publish.py <tag> results/run-1 results/run-2 results/run-3`.
   If the runs pass, it writes `published/<tag>/`, commits it, and tags the
   commit. The same commit removes the directory of any earlier publication
   of that release. Then push the commit and the tag; `publish.py` prints
   the command. If the push is rejected because `origin` moved, merge
   rather than rebase: a rebase changes the publication commit's parent, and
   `--check` needs it to be the commit that the runs were made at.

If `publish.py` refuses, fix what it names and run it again. If it names a
time that varies between the runs by more than the tolerance, the machine
was busy. `publish.py` accepts runs only at the commit that they were made
at, so a later publication needs new runs, made at its own commit.

Among its checks, `publish.py` refuses to publish unless:

- there are at least three runs, from different directories, with different
  samples;
- the tag is new, and no later publication of its release exists;
- the tree is clean, a branch is checked out, and `HEAD` is the commit that
  every run was made at; no run recorded a tree with changes, or a harness
  that changed during the run;
- every run has `machine.json` and every required leg, and no leg lists
  anything under `failed`;
- every Hyperlark package came from its registry, at the version that the
  tag names, except the `rust-source` leg's: those came from
  `Hyperlark Source v<release>`, a checkout at the release's tag with no
  changes;
- every row's `best_s` and `median_s` are the least and the median of its
  `samples_s`;
- each leg's file holds exactly the rows that `TABLES` in
  `tools/publish.py` lists for that leg, one for each table and each
  library in it: a missing row fails, and so does a row that `TABLES`
  doesn't list;
- every field of a leg file other than `rows` is the same in all the runs,
  and so is `machine.json` apart from the load;
- in each table each library's time relative to Hyperlark's varies between
  the runs by no more than 1.25×.

With a publication's tag checked out and a clean tree,
`tools/publish.py --check <tag>` repeats the checks on the runs under
`runs/`, which must have been made at the tag's parent commit. It also
checks that the directory holds a publication's files and nothing else, and
rebuilds the merged files from `runs/` and `REPORT.md` from those. It fails
if any rebuilt file differs from the committed one.

### Checking a publication on your machine

```sh
git checkout <tag>
# every leg three times, as the publication was made; needs Hyperlark Source
for n in 1 2 3; do HYPERLARK_SOURCE=<dir> RESULTS=results/run-$n ./run.sh; done
# without Hyperlark Source: the other legs
for n in 1 2 3; do RESULTS=results/run-$n ./run.sh python js rust; done
tools/compare.py --ratios --base published/<tag> --new results/run-1 results/run-2 results/run-3
```

Use the CPython and Node versions that the publication's `REPORT.md` names,
since the ratios move with them: set CPython's in `python/.python-version`
(e.g. `3.14.4+gil`), and put that Node first on `PATH`. Milliseconds differ between machines, so
`--ratios` shows each library's time relative to Hyperlark's in the same
table, for the publication and for your runs, and lists any failed checks on either side. It applies no limit,
because the ratios differ between CPUs too.

## Repository layout

```
run.sh
inputs/     input files, grammars/, SHA256SUMS, NOTICE, expected.json,
            c/ and atis/ (written by tools/c.py and tools/atis.py, ignored
            by git)
python/     bench.py (the harness), common.py, json_libs.py, calc_libs.py,
            ambig_libs.py, tree_libs.py (what c_libs.py and atis_libs.py
            share), c_libs.py, atis_libs.py, builds.py, pyproject.toml, uv.lock
js/         bench.mjs (the harness), common.mjs, json_libs.mjs, calc_libs.mjs,
            ambig_libs.mjs, tree_libs.mjs, c_libs.mjs, atis_libs.mjs,
            package.json, package-lock.json
rust/       Cargo.toml, Cargo.lock, src/main.rs (runs each library's binary),
            src/lib.rs (the code they share),
            src/bin/<library>/: each library's binary, and its grammars
tools/      expected.py, grammars.py (what c.py and atis.py share), c.py,
            atis.py, machine.py, report.py, compare.py, publish.py
results/    output of the last run (ignored by git)
published/  the publications, one directory per release
```

## License

This repository is under the MIT license (`LICENSE`). The json, calc and
python grammars are adapted from Lark and keep Lark's MIT license
(`inputs/grammars/NOTICE`). The chumsky JSON parser is adapted from
chumsky's example, under its MIT license (`rust/NOTICE`).
`inputs/tree_sitter_lexer.i` comes from tree-sitter and keeps its MIT
license, except for the parts that come from ICU's headers through
tree-sitter's copy of them, which keep ICU's license (`inputs/NOTICE`
holds both). Hyperlark itself is under its own license: https://hyperlark.io/licensing/

The ATIS files that `tools/atis.py` writes under `inputs/atis/` are not part
of this repository, and they are not under its license. `inputs/atis/NOTICE`
holds NLTK's notices for them. The license that the notices point to, CC
BY-NC-SA 3.0, does not allow commercial use. See
[The ATIS workloads](#the-atis-workloads).
