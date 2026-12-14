use tree_sitter::{Node, Parser};

use harness::{json_str, Json};

pub fn new_parser() -> Parser {
    let mut p = Parser::new();
    p.set_language(&tree_sitter_json::LANGUAGE.into())
        .expect("load tree-sitter-json");
    p
}

// Build the native value tree by walking the tree-sitter CST's NAMED children
// (anonymous punctuation `{ } [ ] , :` is skipped by `named_child`).
fn build(node: Node, src: &[u8]) -> Json {
    match node.kind() {
        "document" => build(node.named_child(0).expect("document has a value"), src),
        "object" => Json::Obj(
            (0..node.named_child_count())
                .map(|i| {
                    let pair = node.named_child(i).unwrap();
                    let k = pair.child_by_field_name("key").expect("pair key");
                    let v = pair.child_by_field_name("value").expect("pair value");
                    (json_str(k.utf8_text(src).unwrap()), build(v, src))
                })
                .collect(),
        ),
        "array" => Json::Arr(
            (0..node.named_child_count())
                .map(|i| build(node.named_child(i).unwrap(), src))
                .collect(),
        ),
        "string" => Json::Str(json_str(node.utf8_text(src).unwrap())),
        "number" => Json::Num(node.utf8_text(src).unwrap().parse().unwrap()),
        "true" => Json::Bool(true),
        "false" => Json::Bool(false),
        "null" => Json::Null,
        other => unreachable!("unexpected tree-sitter node kind {other:?}"),
    }
}

pub fn parse(p: &mut Parser, input: &str) -> Json {
    let tree = p.parse(input, None).expect("tree-sitter json parse");
    let root = tree.root_node();
    assert!(!root.has_error(), "tree-sitter reported errors");
    build(root, input.as_bytes())
}
