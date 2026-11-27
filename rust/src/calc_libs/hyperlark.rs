//! Hyperlark's routes to a calc value, as for JSON.
use std::vec::Drain;

use hyperlark::{Fold, FoldLeaf, Sink, Token};

fn calc_leaf(name: &str, text: &str) -> f64 {
    match name {
        "NUMBER" => text.parse::<f64>().unwrap(),
        _ => 1.0,
    }
}

fn calc_rule(name: &str, mut kids: impl Iterator<Item = f64>) -> f64 {
    let mut kid = || kids.next().expect("a child");
    match name {
        "add" => kid() + kid(),
        "sub" => kid() - kid(),
        "mul" => kid() * kid(),
        "div" => kid() / kid(),
        "neg" => -kid(),
        "var" => 1.0,
        // NAME, then the sum.
        "assign_var" => {
            kid();
            kid()
        }
        _ => kid(),
    }
}

/// The value of a calc.lark parse, by either route, as `JsonValue`.
pub struct CalcValue;

impl Fold for CalcValue {
    type Value = f64;
    fn leaf(&mut self, name: &str, leaf: FoldLeaf<'_>) -> f64 {
        calc_leaf(name, leaf.text())
    }
    fn rule(&mut self, name: &str, kids: Vec<f64>) -> f64 {
        calc_rule(name, kids.into_iter())
    }
}

impl Sink for CalcValue {
    type Value = f64;
    fn token(&mut self, name: &str, token: &Token) -> f64 {
        calc_leaf(name, token.value())
    }
    fn rule(&mut self, name: &str, kids: Drain<'_, Option<f64>>) -> f64 {
        calc_rule(name, kids.map(Option::unwrap))
    }
}

/// hyperlark-core's route, as for JSON (`json_libs::hyperlark::core`).
#[cfg(feature = "source")]
pub mod core {
    use hyperlark_core as hl;

    #[derive(Clone, Copy)]
    enum Rule {
        First,
        Add,
        Sub,
        Mul,
        Div,
        Neg,
        Var,
        AssignVar,
    }

    pub struct CalcIds {
        lark: hl::Lark,
        table: std::sync::Arc<hl::ParseTable>,
        number: Option<hl::TokenId>,
        /// Indexed by display id.
        rules: Vec<Rule>,
    }

    impl CalcIds {
        pub fn new(grammar: &str) -> CalcIds {
            let options = hl::LarkOptions {
                parser: Some(hl::ParserKind::Lalr),
                maybe_placeholders: Some(false),
                ..hl::LarkOptions::default()
            };
            let lark = hl::Lark::from_lark_source(grammar, options).expect("build the hyperlark-core parser");
            assert!(lark.rpn_safe(), "calc.lark needs the tree");
            let table = lark.parse_table();
            let rules = (table.display_names.iter())
                .map(|name| match name.as_str() {
                    "add" => Rule::Add,
                    "sub" => Rule::Sub,
                    "mul" => Rule::Mul,
                    "div" => Rule::Div,
                    "neg" => Rule::Neg,
                    "var" => Rule::Var,
                    "assign_var" => Rule::AssignVar,
                    _ => Rule::First,
                })
                .collect();
            let number = table.token_id("NUMBER");
            CalcIds { lark, table, number, rules }
        }

        pub fn parse(&self, text: &str) -> f64 {
            let (mut spans, mut stack) = (Vec::new(), Vec::new());
            let mut fold = hl::RpnFold::new(&self.table, &mut spans, Sink { ids: self, stack: &mut stack });
            self.lark.parse_fold(text, None, &mut fold).expect("parse");
            stack.pop().expect("one value")
        }
    }

    struct Sink<'a> {
        ids: &'a CalcIds,
        stack: &'a mut Vec<f64>,
    }

    impl hl::RpnSink for Sink<'_> {
        fn token(&mut self, token: &hl::Token) -> Result<(), hl::Stop> {
            let id = Some(token.type_id);
            self.stack.push(if id == self.ids.number { token.value.as_str().parse::<f64>().unwrap() } else { 1.0 });
            Ok(())
        }

        fn hole(&mut self) -> Result<(), hl::Stop> {
            unreachable!("the parser is built with maybe_placeholders off")
        }

        fn rule(&mut self, id: hl::DisplayId, children: usize) -> Result<(), hl::Stop> {
            let stack = &mut *self.stack;
            let at = stack.len() - children;
            let value = match self.ids.rules[id.index()] {
                Rule::First => stack[at],
                Rule::Add => stack[at] + stack[at + 1],
                Rule::Sub => stack[at] - stack[at + 1],
                Rule::Mul => stack[at] * stack[at + 1],
                Rule::Div => stack[at] / stack[at + 1],
                Rule::Neg => -stack[at],
                Rule::Var => 1.0,
                // NAME, then the sum.
                Rule::AssignVar => stack[at + 1],
            };
            stack.truncate(at);
            stack.push(value);
            Ok(())
        }
    }
}
