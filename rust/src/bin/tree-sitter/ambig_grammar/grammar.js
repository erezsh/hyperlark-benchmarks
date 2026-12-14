// ambig.lark for tree-sitter: no precedence and no associativity. The
// conflicts entry lets the generator keep the conflicts, so the parser splits
// (GLR) where a line has more than one parse, and returns one of them.
//
// src/parser.c and src/tree_sitter/parser.h are generated from this file by
// tree-sitter-cli 0.24.7 (`tree-sitter generate`, in this directory).
module.exports = grammar({
  name: "ambig",
  extras: $ => [/[ \t]/],
  conflicts: $ => [[$.add, $.mul], [$.add], [$.mul]],
  rules: {
    start: $ => $._e,
    _e: $ => choice($.add, $.mul, $.number),
    add: $ => seq($._e, "+", $._e),
    mul: $ => seq($._e, "*", $._e),
    number: _ => /\d+/,
  },
});
