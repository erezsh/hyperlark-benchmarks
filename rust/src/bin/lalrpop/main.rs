//! lalrpop's rows, with its built-in lexer and with a logos lexer.
use harness::{CalcWorkload, JsonWorkload};

mod calc;
mod json;

fn main() {
    harness::child(|run| {
        let w = JsonWorkload::load();
        let p = json::builtin::JsonParser::new();
        w.row(run, "lalrpop-builtin-lexer", |t| json::parse_builtin(&p, t));
        let p = json::with_logos::JsonParser::new();
        w.row(run, "lalrpop-logos-lexer", |t| json::parse_logos(&p, t));

        let w = CalcWorkload::load();
        let p = calc::builtin::CalcParser::new();
        w.row(run, "lalrpop-builtin-lexer", |l| calc::parse_builtin(&p, l));
        let p = calc::with_logos::CalcParser::new();
        w.row(run, "lalrpop-logos-lexer", |l| calc::parse_logos(&p, l));
    });
}

#[cfg(test)]
mod tests {
    #[test]
    fn reads_the_json_edge_cases() {
        let input = harness::EDGE_CASE_INPUT;
        let got = [
            ("lalrpop-builtin-lexer", super::json::parse_builtin(&super::json::builtin::JsonParser::new(), input)),
            ("lalrpop-logos-lexer", super::json::parse_logos(&super::json::with_logos::JsonParser::new(), input)),
        ];
        for (lib, v) in got {
            assert!(v == harness::edge_case_value(), "{lib}: {v:?}");
        }
    }
}
