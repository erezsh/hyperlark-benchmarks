# Hyperlark benchmarks

This repository times Hyperlark's released packages against other parsers in
Python, JavaScript (WASM) and Rust. Every library in a leg parses the same
input bytes, and every library's output is checked before it is timed.

Hyperlark is a Rust reimplementation of the Lark parsing toolkit. The packages
under test are pinned in the lock files:

| Leg | Package | Version |
|---|---|---|
| Python | PyPI `hyperlark` | 0.1.0b4 |
| JavaScript | npm `@hyperlark/hyperlark` | 0.1.0-beta.4 |
| Rust | crates.io `hyperlark` | 0.1.0-beta.4 |
| Rust, built from Hyperlark Source | a Hyperlark Source checkout | v0.1.0-beta.4 (the checkout's tag) |

## Requirements

- Linux on x86_64 or aarch64, with glibc 2.17 or later. The Rust crate links a
  prebuilt parser that is built for those targets. The Python and JavaScript
  legs have been run on Linux only.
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
- Network access to PyPI, the npm registry, crates.io,
  static.rust-lang.org and GitHub. uv downloads its CPython from GitHub
  unless it already has it.
- About 400 MB of disk in the checkout, and about 500 MB more for Rust
  1.96.0 if rustup doesn't have it yet. A first run takes a few minutes.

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
   workload it enumerates every way to bracket each line. `run.sh` runs
   `tools/expected.py --check`, which fails if the file is out of date.
   `json_large.json` repeats a key in 7 objects, and the JSON digest counts
   every member, repeated keys included.
3. **A library's output must match before it is timed.** Numbers must
   match exactly, bit for bit (NaN matches NaN).
   - Python: the JSON digest (the sum of every number, each truncated to an
     integer) and every calc answer. In the build table, Hyperlark, Lark
     and lark-cython must build the same trees.
   - JavaScript: the JSON value must deep-equal the value from `JSON.parse`,
     and every calc answer must match. For each ambiguous line, the sorted
     values of all its parses must match.
   - Rust: every library must build the same JSON value (equal to nom's), its
     digest must match, and every calc answer must match.

   A library that fails the check or raises an error is not timed. It is
   listed under `failed` in its leg's JSON and in the report, and `run.sh`
   exits non-zero. In Rust, a library's error ends the leg instead.
4. **The code that runs is the released code.** The lock files pin each
   package by hash: `uv.lock` records the sha256 of each wheel or source
   archive from PyPI (lark-cython comes as a source archive),
   `package-lock.json` each package's npm integrity hash, and `Cargo.lock`
   each crate's checksum. The installers verify them.

## Method

- Each parser is built once, outside the timed loop.
- The timed loop does warm-up runs, then records the best of N runs. Python
  and JavaScript do 25 runs after 5 warm-up runs. Rust does 50 after 10. The
  median is recorded too, as `median_s`.
- JavaScript: the timed loop keeps the value that each parse returns in a
  variable, and does not read it. Keeping the value is enough to stop an
  engine from skipping the work of building it. Reading the whole value
  back adds the same time to every row in a table, which narrows the
  ratios between rows.
- Python: the harness collects garbage before each measurement, so no row
  pays for garbage that earlier rows left behind.
- Rust: the harness is built with `lto = true` and `codegen-units = 1`.
  Hyperlark's prebuilt core comes already compiled.
- Python also times building an LALR parser, Hyperlark against Lark and
  lark-cython, on four grammars (json, calc, escaped, python). lark-cython
  takes no postlex, so it has no row for python, whose grammar needs an
  Indenter. For each grammar and library it
  builds 1 warm-up parser and then 5 new parsers. It times each new parser
  three ways: its construction (`construct`), its first pass over the input
  (`first_parse`), and the two together (`first_use`). All three are
  measured on that same parser. Each metric's figure is the best of the 5.
  For json, escaped and python, that first pass is one parse. The calc input
  has one expression per line, so its first pass is 72 parses, one per line.
  Hyperlark builds its lexers during the first parse of that pass. The best
  construction and the best first pass can come from different parsers.
  Their sum is then lower than what any single new parser cost. `first_use`
  is what one new parser costs up to the end of its first pass over the
  input. The first parser that a process builds costs more, in both
  libraries. Every parse in these rows builds the whole tree. Lark's
  `parse()` does. Hyperlark's `parse()` returns a tree that builds its nodes
  as they are read, so the harness calls `parse_eager()` instead.
- A run measures one machine, and milliseconds differ between machines.
  Compare rows within a table.

## Inputs

| File | Contents |
|---|---|
| `json_large.json` | 134 KB. 240 generated values, nested up to three deep, so structure does most of the work. |
| `calc_large.txt` | 85 KB. 720 arithmetic expressions, one parse per line. |
| `json_scan.json` | 1 MB. 430 strings of about 2.5 KB each, so the lexer does most of the work. JavaScript leg only. |
| `json_medium.json`, `calc_medium.txt`, `escaped_medium.txt`, `python_medium.py` | The inputs for the Python build table. |
| `ambig.txt` | 12 lines of sums and products of single digits, with 4 to 9 operators. `ambig.lark` gives the operators no precedence and no associativity, so a line with n operators has Catalan(n) parses, 13,818 in all. JavaScript leg only. |
| `grammars/` | `json.lark`, `calc.lark`, `escaped.lark`, `python.lark`, `ambig.lark`. |

Every library's calc grammar accepts the whole language of `calc.lark`:
numbers in the forms of Lark's `common.NUMBER` (`1`, `1.`, `1.5` and `.5`,
each with an optional exponent), unary minus, and an assignment
`NAME = sum`. The input uses only part of that language: integers, names,
`+ - * /` and parentheses.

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
| Hyperlark LALR, Lark 1.3.1 LALR | A transformer passed to `Lark(..., parser="lalr", transformer=...)` computes the result during the parse. No tree is built. |
| lark-cython 0.0.17 | Lark's LALR with lark-cython's parser and lexer (a plugin). The same transformer runs during the parse. It reads each number token's `value`, because lark-cython's tokens are not `str`. |
| Hyperlark Earley, Lark Earley | Parse to a tree, then the same transformer. |
| sly 0.5 | LALR reduce actions. |
| parsimonious 0.11.0 | A PEG tree, then a plain walk. |

### JavaScript
| Library | Route to the result |
|---|---|
| Hyperlark LALR | A transformer passed to `Lark`. |
| `hyperlark-tree` | Parse to a tree, then a plain walk. |
| Hyperlark Earley | Parse to a tree, then a plain recursive walk that calls a `Transformer`'s callbacks. In 0.1.0-beta.4 the `Transformer` class costs several times a plain walk per node. |
| `hyperlark-earley-basic` | The same, with the `basic` lexer. This is the like-for-like row against `nearley`. |
| `hyperlark-earley-complete` | The same, with the `dynamic_complete` lexer. This is the like-for-like row against `nearley-scannerless`. |
| peggy 4.2.0, chevrotain 11.2.0 | Grammar actions. |
| nearley 2.20.1 | Postprocessors, on the tokens of a small lexer. |
| `nearley-scannerless` | The same on characters, with no lexer, so it considers every way to split the input. |
| Hyperlark, `ambig` | Earley with the `basic` lexer and `ambiguity: "explicit"`, which keeps every parse under `_ambig` nodes. The walk turns each `_ambig` node into the values of its parses. |
| nearley, `ambig` | Every parse in `results`. Postprocessors build each one, on the tokens of a small lexer. |
| `JSON.parse` | Native. It is there for scale. |

### Rust
| Library | Route to the result |
|---|---|
| Hyperlark | `parse_sink` computes the result during the parse. No tree is built. |
| `hyperlark-tree`, Hyperlark Earley | Parse to a tree, then fold it. Both rows use the same fold. |
| nom 7.1.3 | Combinators that build the value. |
| chumsky 0.9.3 | A typed value. |
| pest 2.8.7, tree-sitter 0.24.7 | A CST, then a walk. |
| lalrpop 0.22.2 | Reduce actions, with its built-in lexer (`lalrpop-builtin-lexer`) or a logos 0.14.4 lexer (`lalrpop-logos-lexer`). |

### Rust, built from Hyperlark Source

The `rust-source` leg builds the same Rust harness with the `hyperlark`
crate's `source` feature, from a Hyperlark Source checkout. Hyperlark
Source comes with a license, so not every reader can run this leg. The leg
times only Hyperlark's rows. Linking Hyperlark from source moves the other
libraries' code, and their times move with it.

| Library | Route to the result |
|---|---|
| Hyperlark | As in Rust, built from source. |
| `hyperlark-tree` | As in Rust, built from source. |
| Hyperlark Earley | As in Rust, built from source. |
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
| `HYPERLARK_CRATES=<dir>` | Rust: a directory of unpacked crate packages, one `<name>-<version>/` directory per crate (`hyperlark`, `hyperlark-types` and both `hyperlark-prebuilt-*`), used in place of crates.io. |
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
| `failed` | One entry per workload and library that raised an error, or whose output failed the check against the reference. In Python's build table the entry is per input, and the check is that every library in that table builds the same trees. |
| `rows` | One row per timed cell: `{workload, lib, metric, bytes, targets, best_s, median_s, samples_s}`, where `samples_s` holds the time of every timed run. Of these three times, a publication's merged files keep only `best_s`. |

`metric` is `parse`, `construct`, `first_parse` or `first_use`. Python's
build table has its own inputs, and each of them is a workload of its own:
`json_medium`, `calc_medium`, `escaped_medium` and `python_medium`. A table
is one leg's rows for one workload and metric.

## Publishing results

A publication is a set of runs that `tools/publish.py` has checked,
committed under `published/<tag>/` and tagged. The tag names the Hyperlark
release that was measured, as in `v0.1.0-beta.4`. A later publication of
the same release adds `-2`, `-3` and so on to the tag.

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
inputs/     input files, grammars/, SHA256SUMS, expected.json
python/     bench.py (the harness), common.py, json_libs.py, calc_libs.py,
            builds.py, pyproject.toml, uv.lock
js/         bench.mjs (the harness), common.mjs, json_libs.mjs, calc_libs.mjs,
            ambig_libs.mjs, package.json, package-lock.json
rust/       Cargo.toml, Cargo.lock, src/main.rs (the harness),
            src/json_libs/ and src/calc_libs/: a file per library, and its grammars
tools/      expected.py, machine.py, report.py, compare.py, publish.py
results/    output of the last run (ignored by git)
published/  the publications, one directory per release
```

## License

This repository is under the MIT license (`LICENSE`). The json, calc and
python grammars are adapted from Lark and keep Lark's MIT license
(`inputs/grammars/NOTICE`). The chumsky JSON parser is adapted from
chumsky's example, under its MIT license (`rust/NOTICE`). Hyperlark itself is under its own license: https://hyperlark.io/licensing/
