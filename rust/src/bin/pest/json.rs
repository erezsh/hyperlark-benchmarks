use pest::iterators::Pair;
use pest::Parser;
use pest_derive::Parser;

use harness::{json_str, Json};

#[derive(Parser)]
#[grammar = "bin/pest/json.pest"]
pub struct JsonParser;

// Build the native value tree from the pest CST (the `value` rule is silent,
// so its matched alternative — object/array/string/number/boolean/null —
// surfaces directly).
fn build(pair: Pair<Rule>) -> Json {
    match pair.as_rule() {
        Rule::object => Json::Obj(
            pair.into_inner()
                .map(|p| {
                    // `pair` = string ":" value → inner is [string, value].
                    let mut it = p.into_inner();
                    let k = json_str(it.next().unwrap().as_str());
                    (k, build(it.next().unwrap()))
                })
                .collect(),
        ),
        Rule::array => Json::Arr(pair.into_inner().map(build).collect()),
        Rule::string => Json::Str(json_str(pair.as_str())),
        Rule::number => Json::Num(pair.as_str().parse().unwrap()),
        Rule::boolean => Json::Bool(pair.as_str() == "true"),
        Rule::null => Json::Null,
        other => unreachable!("unexpected pest rule {other:?}"),
    }
}

pub fn parse(input: &str) -> Json {
    let mut pairs = JsonParser::parse(Rule::json, input).expect("pest json parse");
    build(pairs.next().expect("json has a top-level value"))
}
