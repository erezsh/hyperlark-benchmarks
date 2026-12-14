//! pest's row: JSON only, with a pest grammar (json.pest).
mod json;

fn main() {
    harness::child(|run| harness::JsonWorkload::load().row(run, "pest", json::parse));
}

#[cfg(test)]
mod tests {
    #[test]
    fn reads_the_json_edge_cases() {
        let v = super::json::parse(harness::EDGE_CASE_INPUT);
        assert!(v == harness::edge_case_value(), "{v:?}");
    }
}
