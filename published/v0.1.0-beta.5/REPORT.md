# Results

Apple (aarch64, 14 cores), Ubuntu 26.04.1 LTS, kernel 7.0.14.
Best of N warm runs; shorter is faster. Every library's output was checked against the reference before it was timed.
Publication v0.1.0-beta.5, 2026-12-14: each figure is the best over 3 runs.

## Python

hyperlark 0.1.0b5 (from pypi); lark master at 70bc2f7, lark-cython 0.0.17, sly 0.5, parsimonious 0.11.0, parglare 0.22.0, spark-parser 1.9.0, nltk 3.10.4; CPython 3.14.8. best of 25 after 5 warm-up runs; construction, and a new parser's first pass over the input, best of 5 after 1, in one process and as the first parser of a new process (cold); c, best of 5 after 1.

**JSON, 134 KB, structure-heavy**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 4.75 | 1.00× |
| lark-cython | 36.48 | 7.68× |
| **hyperlark-earley** | 37.78 | 7.95× |
| sly | 41.06 | 8.64× |
| lark | 49.33 | 10.38× |
| parsimonious | 114.88 | 24.17× |
| lark-earley | 1202.74 | 253.07× |

**calc, 720 expressions (85 KB), one parse each**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 6.37 | 1.00× |
| sly | 37.65 | 5.91× |
| lark-cython | 51.42 | 8.07× |
| **hyperlark-earley** | 52.48 | 8.23× |
| lark | 65.70 | 10.31× |
| parsimonious | 120.44 | 18.90× |
| lark-earley | 1223.99 | 192.03× |

**ambiguous sums and products, 12 lines with 4 to 9 operators, every parse's value**

| library | ms | vs Hyperlark |
|---|--:|--:|
| parglare | 5.56 | 0.12× |
| **hyperlark** | 47.59 | 1.00× |
| lark | 71.01 | 1.49× |
| nltk | 73.21 | 1.54× |

**the same ambiguous lines, one parse each, chosen by the parser**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 0.38 | 1.00× |
| spark-parser | 1.46 | 3.82× |
| parglare | 3.12 | 8.14× |
| lark | 9.60 | 25.05× |
| nltk | 28.60 | 74.68× |

**C with no symbol table, 337 top-level declarations of tree-sitter's lexer.c, one parse each, chosen by the parser**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 46.80 | 1.00× |
| spark-parser | 93.80 | 2.00× |
| parglare | 205.27 | 4.39× |
| lark | 1109.73 | 23.71× |
| nltk | 3415.66 | 72.98× |

**Building an LALR parser** (ms)

| input | library | build | build + first pass | cold build | cold build + first pass | warm parse |
|---|---|--:|--:|--:|--:|--:|
| calc_medium | **hyperlark** | 0.76 | 1.81 | 2.84 | 3.97 | 0.75 |
| calc_medium | lark | 4.14 | 11.24 | 8.86 | 16.23 | 6.70 |
| calc_medium | lark-cython | 4.15 | 9.49 | 8.85 | 14.74 | 5.11 |
| escaped_medium | **hyperlark** | 0.27 | 0.39 | 2.26 | 2.42 | 0.08 |
| escaped_medium | lark | 2.04 | 3.15 | 6.63 | 7.93 | 1.06 |
| escaped_medium | lark-cython | 1.99 | 2.90 | 6.66 | 7.63 | 0.85 |
| json_medium | **hyperlark** | 0.68 | 1.49 | 2.81 | 3.73 | 0.58 |
| json_medium | lark | 4.29 | 9.72 | 9.05 | 15.08 | 5.10 |
| json_medium | lark-cython | 4.37 | 8.26 | 8.99 | 13.58 | 3.65 |
| python_medium | **hyperlark** | 21.25 | 26.13 | 24.02 | 29.27 | 1.42 |
| python_medium | lark | 238.93 | 257.04 | 244.35 | 269.76 | 15.47 |

## JavaScript (WASM)

@hyperlark/hyperlark 0.1.0-beta.5 (from npm); peggy 4.2.0, chevrotain 11.2.0, nearley 2.20.1, @lezer/lr 1.4.13, @lezer/generator 1.8.1; Node v22.22.1. best of 25 after 5 warm-up runs; c, best of 5 after 1.

**JSON, 134 KB, structure-heavy**

| library | ms | vs Hyperlark |
|---|--:|--:|
| JSON.parse | 0.59 | 0.13× |
| chevrotain | 3.70 | 0.80× |
| **hyperlark** | 4.65 | 1.00× |
| **hyperlark-tree** | 5.62 | 1.21× |
| peggy | 5.63 | 1.21× |
| **hyperlark-earley** | 30.74 | 6.62× |

**JSON, 1 MB of long strings**

| library | ms | vs Hyperlark |
|---|--:|--:|
| JSON.parse | 0.26 | 0.10× |
| **hyperlark-tree** | 2.64 | 1.00× |
| **hyperlark** | 2.66 | 1.00× |
| chevrotain | 3.38 | 1.27× |
| peggy | 18.63 | 7.01× |

**calc, 720 expressions (85 KB), one parse each**

| library | ms | vs Hyperlark |
|---|--:|--:|
| chevrotain | 4.82 | 0.89× |
| **hyperlark** | 5.43 | 1.00× |
| peggy | 5.48 | 1.01× |
| **hyperlark-tree** | 6.62 | 1.22× |
| nearley | 14.22 | 2.62× |
| **hyperlark-earley-basic** | 25.48 | 4.69× |
| **hyperlark-earley** | 40.65 | 7.48× |
| **hyperlark-earley-complete** | 57.59 | 10.60× |
| nearley-scannerless | 75.79 | 13.95× |

**ambiguous sums and products, 12 lines with 4 to 9 operators, every parse's value**

| library | ms | vs Hyperlark |
|---|--:|--:|
| nearley | 5.46 | 0.99× |
| **hyperlark** | 5.50 | 1.00× |

**the same ambiguous lines, one parse each, chosen by the parser**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 0.23 | 1.00× |
| lezer | 0.27 | 1.16× |
| nearley | 4.16 | 17.82× |

**C with no symbol table, 337 top-level declarations of tree-sitter's lexer.c, one parse each, chosen by the parser**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 19.22 | 1.00× |
| nearley | 24.32 | 1.27× |

## Rust

hyperlark 0.1.0-beta.5 (from crates.io), hyperlark-prebuilt-aarch64-linux-gnu 0.1.0-beta.5 (from crates.io), hyperlark-types 0.1.0-beta.5 (from crates.io); bnf 0.6.0, chumsky 0.9.3, lalrpop 0.22.2, lalrpop-util 0.22.2, logos 0.14.4, nom 7.1.3, pest 2.8.7, rustemo 0.9.1, santiago 1.3.1, tree-sitter 0.24.7, tree-sitter-json 0.24.8, tree-sitter-language 0.1.9; rustc 1.96.0 (ac68faa20 2026-05-25). best of 50 after 10 warm-up runs; c, best of 5 after 1.

**JSON, 134 KB, structure-heavy**

| library | ms | vs Hyperlark |
|---|--:|--:|
| nom | 0.69 | 0.30× |
| lalrpop-logos-lexer | 1.07 | 0.46× |
| lalrpop-builtin-lexer | 1.54 | 0.67× |
| pest | 1.68 | 0.73× |
| **hyperlark** | 2.30 | 1.00× |
| **hyperlark-tree** | 2.83 | 1.23× |
| tree-sitter | 9.55 | 4.15× |
| chumsky | 10.50 | 4.56× |
| **hyperlark-earley** | 18.27 | 7.94× |

**calc, 720 expressions (85 KB), one parse each**

| library | ms | vs Hyperlark |
|---|--:|--:|
| nom | 0.40 | 0.16× |
| lalrpop-logos-lexer | 0.69 | 0.27× |
| **hyperlark** | 2.57 | 1.00× |
| **hyperlark-tree** | 3.32 | 1.29× |
| lalrpop-builtin-lexer | 4.54 | 1.77× |
| **hyperlark-earley** | 23.09 | 8.97× |

**ambiguous sums and products, 12 lines with 4 to 9 operators, every parse's value**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 1.99 | 1.00× |
| bnf | 37.75 | 19.00× |
| rustemo | 1847.60 | 929.92× |

**the same ambiguous lines, one parse each, chosen by the parser**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 0.13 | 1.00× |
| tree-sitter | 0.25 | 1.88× |
| rustemo | 0.72 | 5.39× |
| santiago | 7.24 | 54.57× |
| bnf | 9.81 | 73.95× |

**C with no symbol table, 337 top-level declarations of tree-sitter's lexer.c, one parse each, chosen by the parser**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 12.70 | 1.00× |
| rustemo | 31.79 | 2.50× |
| bnf | 59.29 | 4.67× |
| santiago | 72.82 | 5.74× |

## Rust, built from Hyperlark Source

hyperlark 0.1.0-beta.5 (from Hyperlark Source v0.1.0-beta.5), hyperlark-core 0.1.0-beta.5 (from Hyperlark Source v0.1.0-beta.5), hyperlark-types 0.1.0-beta.5 (from Hyperlark Source v0.1.0-beta.5); rustc 1.96.0 (ac68faa20 2026-05-25). best of 50 after 10 warm-up runs; c, best of 5 after 1.

**JSON, 134 KB, structure-heavy**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark-core-fold**\* | 2.18 | 0.96× |
| **hyperlark** | 2.27 | 1.00× |
| **hyperlark-tree** | 2.69 | 1.19× |
| **hyperlark-earley** | 18.20 | 8.03× |

\* Calls hyperlark-core directly: `parse_fold` with an `RpnFold` whose sink dispatches on token and rule ids. The public `hyperlark` crate doesn't have this API.

**calc, 720 expressions (85 KB), one parse each**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark-core-fold**\* | 2.40 | 0.97× |
| **hyperlark** | 2.46 | 1.00× |
| **hyperlark-tree** | 3.18 | 1.29× |
| **hyperlark-earley** | 22.54 | 9.16× |

\* Calls hyperlark-core directly: `parse_fold` with an `RpnFold` whose sink dispatches on token and rule ids. The public `hyperlark` crate doesn't have this API.

**ambiguous sums and products, 12 lines with 4 to 9 operators, every parse's value**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 1.79 | 1.00× |

**the same ambiguous lines, one parse each, chosen by the parser**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 0.13 | 1.00× |

**C with no symbol table, 337 top-level declarations of tree-sitter's lexer.c, one parse each, chosen by the parser**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 12.37 | 1.00× |
