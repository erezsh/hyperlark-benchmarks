//! tree-sitter on ambig.lark's language, with the grammar in ambig_grammar/,
//! which build.rs compiles. tree-sitter's parser splits only where its
//! grammar declares a conflict, and returns one parse, so it has only the
//! ambig_resolve row.
use harness::Expr;
use tree_sitter::{Node, Parser};
use tree_sitter_language::LanguageFn;

extern "C" {
    fn tree_sitter_ambig() -> *const ();
}

// SAFETY: tree_sitter_ambig is the generated parser's entry point, which
// returns its static language table.
const LANGUAGE: LanguageFn = unsafe { LanguageFn::from_raw(tree_sitter_ambig) };

pub fn new_parser() -> Parser {
    let mut p = Parser::new();
    p.set_language(&LANGUAGE.into()).expect("tree-sitter takes the ambig grammar");
    p
}

/// The parse of `text`, which must have no syntax errors.
pub fn parse(p: &mut Parser, text: &str) -> Expr {
    let tree = p.parse(text, None).expect("tree-sitter parses the line");
    let root = tree.root_node();
    assert!(!root.has_error(), "tree-sitter found an error in {text:?}");
    expr(root.named_child(0).expect("an expression"), text.as_bytes())
}

fn expr(n: Node, text: &[u8]) -> Expr {
    match n.kind() {
        "number" => Expr::Num(n.utf8_text(text).unwrap().parse().unwrap()),
        kind => {
            let op = if kind == "add" { '+' } else { '*' };
            let side = |i| expr(n.named_child(i).expect("an operand"), text);
            Expr::op(op, side(0), side(1))
        }
    }
}
