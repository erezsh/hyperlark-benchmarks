//! Hyperlark's routes to a `Json`: a `Fold` over the tree, or a `Sink` that
//! `parse_sink` calls during the parse.
use std::vec::Drain;

use hyperlark::{Fold, FoldLeaf, Sink, Token};

use super::{json_str, Json};

fn json_leaf(name: &str, text: &str) -> Json {
    match name {
        "SIGNED_NUMBER" => Json::Num(text.parse::<f64>().unwrap()),
        "ESCAPED_STRING" => Json::Str(json_str(text)),
        _ => Json::Null,
    }
}

/// json.lark's rules to `Json`. A `pair` travels as a one-member `Obj`, which
/// `object` unwraps.
fn json_rule(name: &str, mut kids: impl Iterator<Item = Json>) -> Json {
    match name {
        "string" | "number" => kids.next().expect("one child"),
        "true" => Json::Bool(true),
        "false" => Json::Bool(false),
        "null" => Json::Null,
        "array" => Json::Arr(kids.collect()),
        "pair" => {
            let Some(Json::Str(key)) = kids.next() else { unreachable!("pair key is not a string") };
            Json::Obj(vec![(key, kids.next().expect("pair value"))])
        }
        "object" => Json::Obj(
            kids.map(|k| match k {
                Json::Obj(mut member) => member.pop().expect("one-member Obj"),
                _ => unreachable!("object child is not a pair"),
            })
            .collect(),
        ),
        _ => kids.last().expect("passthrough child"),
    }
}

/// The value of a json.lark parse, by either route: as a `Fold` over the
/// tree, or as a `Sink` that `parse_sink` calls during the parse.
pub struct JsonValue;

impl Fold for JsonValue {
    type Value = Json;
    fn leaf(&mut self, name: &str, leaf: FoldLeaf<'_>) -> Json {
        json_leaf(name, leaf.text())
    }
    fn rule(&mut self, name: &str, kids: Vec<Json>) -> Json {
        json_rule(name, kids.into_iter())
    }
}

// The parsers are built with maybe_placeholders off, so no child is a hole.
impl Sink for JsonValue {
    type Value = Json;
    fn token(&mut self, name: &str, token: &Token) -> Json {
        json_leaf(name, token.value())
    }
    fn rule(&mut self, name: &str, kids: Drain<'_, Option<Json>>) -> Json {
        json_rule(name, kids.map(Option::unwrap))
    }
}

/// hyperlark-core's route, which the public crate doesn't have: `parse_fold`
/// with an `RpnFold` whose sink dispatches on token and rule ids, resolved
/// from their names once, and keeps its own value stack. The public
/// `parse_sink` takes the same route in a source build, looking up each
/// token's and rule's name and calling the `Sink` with it.
#[cfg(feature = "source")]
pub mod core {
    use hyperlark_core as hl;

    use super::super::{json_str, Json};

    #[derive(Clone, Copy)]
    enum Rule {
        First,
        Last,
        True,
        False,
        Null,
        Array,
        Pair,
        Object,
    }

    pub struct JsonIds {
        lark: hl::Lark,
        table: std::sync::Arc<hl::ParseTable>,
        number: Option<hl::TokenId>,
        string: Option<hl::TokenId>,
        /// Indexed by display id.
        rules: Vec<Rule>,
    }

    impl JsonIds {
        pub fn new(grammar: &str) -> JsonIds {
            let options = hl::LarkOptions {
                parser: Some(hl::ParserKind::Lalr),
                maybe_placeholders: Some(false),
                ..hl::LarkOptions::default()
            };
            let lark = hl::Lark::from_lark_source(grammar, options).expect("build the hyperlark-core parser");
            // RpnFold's events are the tree's post-order only on such a grammar.
            assert!(lark.rpn_safe(), "json.lark needs the tree");
            let table = lark.parse_table();
            let rules = (table.display_names.iter())
                .map(|name| match name.as_str() {
                    "string" | "number" => Rule::First,
                    "true" => Rule::True,
                    "false" => Rule::False,
                    "null" => Rule::Null,
                    "array" => Rule::Array,
                    "pair" => Rule::Pair,
                    "object" => Rule::Object,
                    _ => Rule::Last,
                })
                .collect();
            let (number, string) = (table.token_id("SIGNED_NUMBER"), table.token_id("ESCAPED_STRING"));
            JsonIds { lark, table, number, string, rules }
        }

        pub fn parse(&self, text: &str) -> Json {
            let (mut spans, mut stack) = (Vec::new(), Vec::new());
            let mut fold = hl::RpnFold::new(&self.table, &mut spans, Sink { ids: self, stack: &mut stack });
            self.lark.parse_fold(text, None, &mut fold).expect("parse");
            stack.pop().expect("one value")
        }
    }

    struct Sink<'a> {
        ids: &'a JsonIds,
        stack: &'a mut Vec<Json>,
    }

    impl hl::RpnSink for Sink<'_> {
        fn token(&mut self, token: &hl::Token) -> Result<(), hl::Stop> {
            let text = token.value.as_str();
            let id = Some(token.type_id);
            self.stack.push(if id == self.ids.number {
                Json::Num(text.parse::<f64>().unwrap())
            } else if id == self.ids.string {
                Json::Str(json_str(text))
            } else {
                Json::Null
            });
            Ok(())
        }

        fn hole(&mut self) -> Result<(), hl::Stop> {
            unreachable!("the parser is built with maybe_placeholders off")
        }

        fn rule(&mut self, id: hl::DisplayId, children: usize) -> Result<(), hl::Stop> {
            let stack = &mut *self.stack;
            let at = stack.len() - children;
            let value = match self.ids.rules[id.index()] {
                Rule::First => {
                    stack.truncate(at + 1);
                    return Ok(());
                }
                Rule::Last => {
                    let last = stack.pop().expect("passthrough child");
                    stack.truncate(at);
                    last
                }
                Rule::True => {
                    stack.truncate(at);
                    Json::Bool(true)
                }
                Rule::False => {
                    stack.truncate(at);
                    Json::Bool(false)
                }
                Rule::Null => {
                    stack.truncate(at);
                    Json::Null
                }
                Rule::Array => Json::Arr(stack.split_off(at)),
                Rule::Pair => {
                    let value = stack.pop().expect("pair value");
                    let Some(Json::Str(key)) = stack.pop() else { unreachable!("pair key is not a string") };
                    Json::Obj(vec![(key, value)])
                }
                Rule::Object => Json::Obj(
                    stack
                        .drain(at..)
                        .map(|k| match k {
                            Json::Obj(mut member) => member.pop().expect("one-member Obj"),
                            _ => unreachable!("object child is not a pair"),
                        })
                        .collect(),
                ),
            };
            stack.push(value);
            Ok(())
        }
    }
}
