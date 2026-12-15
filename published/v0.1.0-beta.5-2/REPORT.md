# Results

Apple (aarch64, 14 cores), Ubuntu 26.04.1 LTS, kernel 7.0.14.
Best of N warm runs; shorter is faster. Every library's output was checked against the reference before it was timed.
Publication v0.1.0-beta.5-2, 2026-12-16: each figure is the best over 3 runs.

## Python

hyperlark 0.1.0b5 (from pypi); lark master at 70bc2f7, lark-cython 0.0.17, sly 0.5, parsimonious 0.11.0, parglare 0.22.0, spark-parser 1.9.0, nltk 3.10.4; CPython 3.14.8. best of 25 after 5 warm-up runs; construction, and a new parser's first pass over the input, best of 5 after 1, in one process and as the first parser of a new process (cold); c, atis, atis_resolve, best of 5 after 1.

**JSON, 134 KB, structure-heavy**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 4.62 | 1.00× |
| lark-cython | 36.85 | 7.98× |
| **hyperlark-earley** | 37.99 | 8.22× |
| sly | 40.99 | 8.87× |
| lark | 49.40 | 10.69× |
| parsimonious | 117.87 | 25.51× |
| lark-earley | 1203.78 | 260.50× |

**calc, 720 expressions (85 KB), one parse each**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 6.62 | 1.00× |
| sly | 37.81 | 5.71× |
| lark-cython | 50.67 | 7.65× |
| **hyperlark-earley** | 52.36 | 7.91× |
| lark | 65.75 | 9.93× |
| parsimonious | 122.76 | 18.54× |
| lark-earley | 1228.88 | 185.55× |

**ambiguous sums and products, 12 lines with 4 to 9 operators, every parse's value**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 4.91 | 1.00× |
| parglare | 5.47 | 1.11× |
| lark | 26.35 | 5.36× |
| nltk | 73.26 | 14.91× |

**the same ambiguous lines, one parse each, chosen by the parser**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 0.38 | 1.00× |
| spark-parser | 1.47 | 3.86× |
| parglare | 2.99 | 7.81× |
| lark | 9.83 | 25.71× |
| nltk | 28.31 | 74.07× |

**C with no symbol table, 337 top-level declarations of tree-sitter's lexer.c, one parse each, chosen by the parser**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 46.52 | 1.00× |
| spark-parser | 94.47 | 2.03× |
| parglare | 204.92 | 4.41× |
| lark | 1125.79 | 24.20× |
| nltk | 3375.88 | 72.57× |

**ATIS, an English grammar of 4,592 rules, 10 sentences, every parse as a tree of its own**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 17.50 | 1.00× |
| lark | 3506.29 | 200.32× |
| nltk | 3828.74 | 218.74× |

**the same ATIS sentences, one parse each, chosen by the parser**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 10.70 | 1.00× |
| spark-parser | 86.16 | 8.05× |
| lark | 3502.94 | 327.41× |
| nltk | 4003.79 | 374.23× |

**Building an LALR parser** (ms)

| input | library | build | build + first pass | cold build | cold build + first pass | warm parse |
|---|---|--:|--:|--:|--:|--:|
| calc_medium | **hyperlark** | 0.77 | 1.84 | 2.85 | 3.96 | 0.71 |
| calc_medium | lark | 4.18 | 11.16 | 8.79 | 16.13 | 6.83 |
| calc_medium | lark-cython | 4.12 | 9.50 | 8.76 | 14.63 | 5.13 |
| escaped_medium | **hyperlark** | 0.26 | 0.37 | 2.25 | 2.44 | 0.08 |
| escaped_medium | lark | 2.01 | 3.16 | 6.50 | 7.67 | 1.07 |
| escaped_medium | lark-cython | 2.04 | 2.93 | 6.52 | 7.48 | 0.80 |
| json_medium | **hyperlark** | 0.69 | 1.52 | 2.66 | 3.72 | 0.58 |
| json_medium | lark | 4.37 | 9.66 | 8.87 | 14.85 | 5.14 |
| json_medium | lark-cython | 4.27 | 8.20 | 9.06 | 13.66 | 3.62 |
| python_medium | **hyperlark** | 21.29 | 26.37 | 23.59 | 28.75 | 1.39 |
| python_medium | lark | 237.37 | 256.03 | 244.44 | 269.69 | 15.62 |

## JavaScript (WASM)

@hyperlark/hyperlark 0.1.0-beta.5 (from npm); peggy 4.2.0, chevrotain 11.2.0, nearley 2.20.1, @lezer/lr 1.4.13, @lezer/generator 1.8.1; Node v22.22.1. best of 25 after 5 warm-up runs; c, atis, atis_resolve, best of 5 after 1.

**JSON, 134 KB, structure-heavy**

| library | ms | vs Hyperlark |
|---|--:|--:|
| JSON.parse | 0.61 | 0.13× |
| chevrotain | 3.62 | 0.78× |
| **hyperlark** | 4.64 | 1.00× |
| peggy | 5.49 | 1.18× |
| **hyperlark-tree** | 5.55 | 1.20× |
| **hyperlark-earley** | 30.74 | 6.62× |

**JSON, 1 MB of long strings**

| library | ms | vs Hyperlark |
|---|--:|--:|
| JSON.parse | 0.26 | 0.10× |
| **hyperlark-tree** | 2.66 | 1.00× |
| **hyperlark** | 2.66 | 1.00× |
| chevrotain | 3.35 | 1.26× |
| peggy | 18.36 | 6.89× |

**calc, 720 expressions (85 KB), one parse each**

| library | ms | vs Hyperlark |
|---|--:|--:|
| chevrotain | 4.83 | 0.90× |
| **hyperlark** | 5.36 | 1.00× |
| peggy | 5.41 | 1.01× |
| **hyperlark-tree** | 6.51 | 1.22× |
| nearley | 14.28 | 2.67× |
| **hyperlark-earley-basic** | 25.58 | 4.78× |
| **hyperlark-earley** | 40.67 | 7.59× |
| **hyperlark-earley-complete** | 57.95 | 10.82× |
| nearley-scannerless | 75.16 | 14.03× |

**ambiguous sums and products, 12 lines with 4 to 9 operators, every parse's value**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 2.33 | 1.00× |
| nearley | 5.43 | 2.33× |

**the same ambiguous lines, one parse each, chosen by the parser**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 0.23 | 1.00× |
| lezer | 0.26 | 1.13× |
| nearley | 4.23 | 18.23× |

**C with no symbol table, 337 top-level declarations of tree-sitter's lexer.c, one parse each, chosen by the parser**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 19.26 | 1.00× |
| nearley | 23.57 | 1.22× |

**ATIS, an English grammar of 4,592 rules, 10 sentences, every parse as a tree of its own**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 16.02 | 1.00× |
| nearley | 118.93 | 7.42× |

**the same ATIS sentences, one parse each, chosen by the parser**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 14.71 | 1.00× |
| nearley | 119.73 | 8.14× |

## Rust

hyperlark 0.1.0-beta.5 (from crates.io), hyperlark-prebuilt-aarch64-linux-gnu 0.1.0-beta.5 (from crates.io), hyperlark-types 0.1.0-beta.5 (from crates.io); bnf 0.6.0, chumsky 0.9.3, lalrpop 0.22.2, lalrpop-util 0.22.2, logos 0.14.4, nom 7.1.3, pest 2.8.7, rustemo 0.9.1, santiago 1.3.1, tree-sitter 0.24.7, tree-sitter-json 0.24.8, tree-sitter-language 0.1.9; rustc 1.96.0 (ac68faa20 2026-05-25). best of 50 after 10 warm-up runs; c, atis, atis_resolve, best of 5 after 1.

**JSON, 134 KB, structure-heavy**

| library | ms | vs Hyperlark |
|---|--:|--:|
| nom | 0.70 | 0.31× |
| lalrpop-logos-lexer | 1.08 | 0.47× |
| lalrpop-builtin-lexer | 1.54 | 0.67× |
| pest | 1.69 | 0.74× |
| **hyperlark** | 2.29 | 1.00× |
| **hyperlark-tree** | 2.78 | 1.21× |
| tree-sitter | 9.55 | 4.17× |
| chumsky | 10.43 | 4.55× |
| **hyperlark-earley** | 18.20 | 7.94× |

**calc, 720 expressions (85 KB), one parse each**

| library | ms | vs Hyperlark |
|---|--:|--:|
| nom | 0.40 | 0.16× |
| lalrpop-logos-lexer | 0.69 | 0.27× |
| **hyperlark** | 2.57 | 1.00× |
| **hyperlark-tree** | 3.30 | 1.29× |
| lalrpop-builtin-lexer | 4.57 | 1.78× |
| **hyperlark-earley** | 22.95 | 8.93× |

**ambiguous sums and products, 12 lines with 4 to 9 operators, every parse's value**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 2.04 | 1.00× |
| bnf | 37.91 | 18.60× |
| rustemo | 1844.25 | 904.84× |

**the same ambiguous lines, one parse each, chosen by the parser**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 0.13 | 1.00× |
| tree-sitter | 0.25 | 1.94× |
| rustemo | 0.71 | 5.42× |
| santiago | 7.21 | 54.76× |
| bnf | 9.97 | 75.77× |

**C with no symbol table, 337 top-level declarations of tree-sitter's lexer.c, one parse each, chosen by the parser**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 12.72 | 1.00× |
| rustemo | 31.54 | 2.48× |
| bnf | 58.89 | 4.63× |
| santiago | 72.48 | 5.70× |

**ATIS, an English grammar of 4,592 rules, 10 sentences, every parse as a tree of its own**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 26.31 | 1.00× |
| bnf | 2586.35 | 98.30× |

**the same ATIS sentences, one parse each, chosen by the parser**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 10.12 | 1.00× |
| santiago | 63.77 | 6.30× |
| bnf | 1402.60 | 138.61× |

## Rust, built from Hyperlark Source

hyperlark 0.1.0-beta.5 (from Hyperlark Source v0.1.0-beta.5), hyperlark-core 0.1.0-beta.5 (from Hyperlark Source v0.1.0-beta.5), hyperlark-types 0.1.0-beta.5 (from Hyperlark Source v0.1.0-beta.5); rustc 1.96.0 (ac68faa20 2026-05-25). best of 50 after 10 warm-up runs; c, atis, atis_resolve, best of 5 after 1.

**JSON, 134 KB, structure-heavy**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark-core-fold**\* | 2.14 | 0.96× |
| **hyperlark** | 2.23 | 1.00× |
| **hyperlark-tree** | 2.72 | 1.22× |
| **hyperlark-earley** | 17.81 | 7.97× |

\* Calls hyperlark-core directly: `parse_fold` with an `RpnFold` whose sink dispatches on token and rule ids. The public `hyperlark` crate doesn't have this API.

**calc, 720 expressions (85 KB), one parse each**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark-core-fold**\* | 2.38 | 0.97× |
| **hyperlark** | 2.45 | 1.00× |
| **hyperlark-tree** | 3.18 | 1.30× |
| **hyperlark-earley** | 22.43 | 9.17× |

\* Calls hyperlark-core directly: `parse_fold` with an `RpnFold` whose sink dispatches on token and rule ids. The public `hyperlark` crate doesn't have this API.

**ambiguous sums and products, 12 lines with 4 to 9 operators, every parse's value**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 1.78 | 1.00× |

**the same ambiguous lines, one parse each, chosen by the parser**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 0.13 | 1.00× |

**C with no symbol table, 337 top-level declarations of tree-sitter's lexer.c, one parse each, chosen by the parser**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 12.32 | 1.00× |

**ATIS, an English grammar of 4,592 rules, 10 sentences, every parse as a tree of its own**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 26.05 | 1.00× |

**the same ATIS sentences, one parse each, chosen by the parser**

| library | ms | vs Hyperlark |
|---|--:|--:|
| **hyperlark** | 10.35 | 1.00× |
