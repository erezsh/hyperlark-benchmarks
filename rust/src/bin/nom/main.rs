//! nom's rows: a hand-written parser for each workload.
use harness::{CalcWorkload, JsonWorkload};

mod calc;
mod json;

fn main() {
    harness::child(|run| {
        JsonWorkload::load().row(run, "nom", json::parse);
        CalcWorkload::load().row(run, "nom", calc::parse);
    });
}

#[cfg(test)]
mod tests {
    #[test]
    fn reads_the_json_edge_cases() {
        let v = super::json::parse(harness::EDGE_CASE_INPUT);
        assert!(v == harness::edge_case_value(), "{v:?}");
    }

    #[test]
    fn rejects_escapes_that_json_has_not() {
        for bad in [r#""\a""#, r#""\0""#, r#""\x41""#] {
            assert!(std::panic::catch_unwind(|| super::json::parse(bad)).is_err(), "{bad}");
        }
    }
}
