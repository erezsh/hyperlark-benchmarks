# Results

Apple (aarch64, 14 cores), Ubuntu 26.04.1 LTS, kernel 7.0.14.
Best of N warm runs; shorter is faster. Every library's output was checked against the reference before it was timed.
Publication v0.1.0-beta.4, 2026-12-04: each figure is the best over 3 runs.

## Python

hyperlark 0.1.0b4 (from pypi); lark 1.3.1, lark-cython 0.0.17, sly 0.5, parsimonious 0.11.0; CPython 3.14.8. best of 25 after 5 warm-up runs; construction, and a new parser's first pass over the input, best of 5 after 1.

**JSON, 134 KB, structure-heavy**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 4.73 | 1.00× |
| lark-cython | 35.55 | 7.51× |
| sly | 40.25 | 8.50× |
| lark | 48.57 | 10.26× |
| **hyperlark-earley** | 53.59 | 11.32× |
| parsimonious | 114.88 | 24.27× |
| lark-earley | 1207.97 | 255.15× |

**calc, 720 expressions (85 KB), one parse each**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 6.54 | 1.00× |
| sly | 37.50 | 5.73× |
| lark-cython | 51.18 | 7.82× |
| **hyperlark-earley** | 65.50 | 10.01× |
| lark | 65.52 | 10.01× |
| parsimonious | 121.08 | 18.50× |
| lark-earley | 1288.27 | 196.86× |

**Building an LALR parser** (ms)

| input | library | build | build + first pass | warm parse |
|---|---|--:|--:|--:|
| calc_medium | **hyperlark** | 0.79 | 1.85 | 0.73 |
| calc_medium | lark | 4.17 | 11.17 | 6.81 |
| calc_medium | lark-cython | 4.14 | 9.49 | 5.22 |
| escaped_medium | **hyperlark** | 0.28 | 0.41 | 0.09 |
| escaped_medium | lark | 1.97 | 3.09 | 1.05 |
| escaped_medium | lark-cython | 1.95 | 2.83 | 0.85 |
| json_medium | **hyperlark** | 0.70 | 1.52 | 0.61 |
| json_medium | lark | 4.26 | 9.57 | 5.12 |
| json_medium | lark-cython | 4.23 | 8.14 | 3.70 |
| python_medium | **hyperlark** | 21.05 | 26.15 | 1.49 |
| python_medium | lark | 233.27 | 250.97 | 15.32 |

## JavaScript (WASM)

@hyperlark/hyperlark 0.1.0-beta.4 (from npm); peggy 4.2.0, chevrotain 11.2.0, nearley 2.20.1; Node v22.22.1. best of 25 after 5 warm-up runs.

**JSON, 134 KB, structure-heavy**

| library | ms | vs Hyperlark |
|---|--:|--:|
| JSON.parse | 0.59 | 0.13× |
| chevrotain | 3.56 | 0.77× |
| **hyperlark** | 4.64 | 1.00× |
| **hyperlark-tree** | 5.51 | 1.19× |
| peggy | 5.64 | 1.21× |
| **hyperlark-earley** | 45.20 | 9.74× |

**JSON, 1 MB of long strings**

| library | ms | vs Hyperlark |
|---|--:|--:|
| JSON.parse | 0.26 | 0.10× |
| **hyperlark-tree** | 2.64 | 1.00× |
| **hyperlark** | 2.65 | 1.00× |
| chevrotain | 3.34 | 1.26× |
| peggy | 18.27 | 6.89× |

**calc, 720 expressions (85 KB), one parse each**

| library | ms | vs Hyperlark |
|---|--:|--:|
| chevrotain | 4.60 | 0.87× |
| **hyperlark** | 5.27 | 1.00× |
| peggy | 5.32 | 1.01× |
| **hyperlark-tree** | 6.51 | 1.24× |
| nearley | 15.45 | 2.93× |
| **hyperlark-earley-basic** | 37.88 | 7.18× |
| **hyperlark-earley** | 56.47 | 10.71× |
| nearley-scannerless | 75.21 | 14.26× |
| **hyperlark-earley-complete** | 77.56 | 14.71× |

**ambiguous sums and products, 12 lines with 4 to 9 operators, every parse's value**

| library | ms | vs Hyperlark |
|---|--:|--:|
| nearley | 5.46 | 0.98× |
| **hyperlark** | 5.56 | 1.00× |

## Rust

hyperlark 0.1.0-beta.4 (from crates.io), hyperlark-prebuilt-aarch64-linux-gnu 0.1.0-beta.4 (from crates.io), hyperlark-types 0.1.0-beta.4 (from crates.io); chumsky 0.9.3, lalrpop 0.22.2, lalrpop-util 0.22.2, logos 0.14.4, nom 7.1.3, pest 2.8.7, tree-sitter 0.24.7, tree-sitter-json 0.24.8; rustc 1.96.0 (ac68faa20 2026-05-25). best of 50 after 10 warm-up runs.

**JSON, 134 KB, structure-heavy**

| library | ms | vs Hyperlark |
|---|--:|--:|
| nom | 0.70 | 0.31× |
| lalrpop-logos-lexer | 1.08 | 0.47× |
| lalrpop-builtin-lexer | 1.57 | 0.69× |
| pest | 1.73 | 0.75× |
| **hyperlark** | 2.29 | 1.00× |
| **hyperlark-tree** | 2.79 | 1.22× |
| tree-sitter | 9.42 | 4.12× |
| chumsky | 10.46 | 4.58× |
| **hyperlark-earley** | 30.97 | 13.54× |

**calc, 720 expressions (85 KB), one parse each**

| library | ms | vs Hyperlark |
|---|--:|--:|
| nom | 0.41 | 0.16× |
| lalrpop-logos-lexer | 0.71 | 0.28× |
| **hyperlark** | 2.53 | 1.00× |
| **hyperlark-tree** | 3.23 | 1.28× |
| lalrpop-builtin-lexer | 4.63 | 1.83× |
| **hyperlark-earley** | 37.08 | 14.65× |

## Rust, built from Hyperlark Source

hyperlark 0.1.0-beta.4 (from Hyperlark Source v0.1.0-beta.4), hyperlark-core 0.1.0-beta.4 (from Hyperlark Source v0.1.0-beta.4), hyperlark-types 0.1.0-beta.4 (from Hyperlark Source v0.1.0-beta.4); rustc 1.96.0 (ac68faa20 2026-05-25). best of 50 after 10 warm-up runs.

**JSON, 134 KB, structure-heavy**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark-core-fold**\* | 2.16 | 0.94× |
| **hyperlark** | 2.29 | 1.00× |
| **hyperlark-tree** | 2.67 | 1.17× |
| **hyperlark-earley** | 32.37 | 14.10× |

\* Calls hyperlark-core directly: `parse_fold` with an `RpnFold` whose sink dispatches on token and rule ids. The public `hyperlark` crate doesn't have this API.

**calc, 720 expressions (85 KB), one parse each**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark-core-fold**\* | 2.44 | 0.99× |
| **hyperlark** | 2.47 | 1.00× |
| **hyperlark-tree** | 3.02 | 1.22× |
| **hyperlark-earley** | 36.55 | 14.82× |

\* Calls hyperlark-core directly: `parse_fold` with an `RpnFold` whose sink dispatches on token and rule ids. The public `hyperlark` crate doesn't have this API.
