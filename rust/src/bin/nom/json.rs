use nom::branch::alt;
use nom::bytes::complete::{escaped, tag, take_while, take_while1};
use nom::character::complete::{char, none_of, one_of};
use nom::combinator::{map, opt, recognize};
use nom::multi::separated_list0;
use nom::sequence::{delimited, pair, preceded, separated_pair, tuple};
use nom::IResult;

use harness::{json_str, Json};

fn ws(i: &str) -> IResult<&str, &str> {
    take_while(|c: char| c == ' ' || c == '\t' || c == '\r' || c == '\n')(i)
}

// Recognize the whole `"..."` token (quotes included) so `json_str` unescapes
// it exactly like every other row.
fn string(i: &str) -> IResult<&str, &str> {
    recognize(delimited(
        char('"'),
        // nom's `escaped` fails on an empty string, so `""` needs the `opt`.
        opt(escaped(none_of("\"\\"), '\\', one_of("\"\\/bfnrtu"))),
        char('"'),
    ))(i)
}

fn number(i: &str) -> IResult<&str, f64> {
    map(
        recognize(tuple((
            opt(char('-')),
            take_while1(|c: char| c.is_ascii_digit()),
            opt(preceded(char('.'), take_while1(|c: char| c.is_ascii_digit()))),
            opt(tuple((
                one_of("eE"),
                opt(one_of("+-")),
                take_while1(|c: char| c.is_ascii_digit()),
            ))),
        ))),
        |s: &str| s.parse::<f64>().unwrap(),
    )(i)
}

// The standard nom JSON-value pattern: value = string | number | bool | null |
// array | object — each building its native `Json`.
fn json_value(i: &str) -> IResult<&str, Json> {
    let (i, _) = ws(i)?;
    let (i, out) = alt((
        map(string, |s| Json::Str(json_str(s))),
        map(number, Json::Num),
        map(tag("true"), |_| Json::Bool(true)),
        map(tag("false"), |_| Json::Bool(false)),
        map(tag("null"), |_| Json::Null),
        array,
        object,
    ))(i)?;
    let (i, _) = ws(i)?;
    Ok((i, out))
}

fn array(i: &str) -> IResult<&str, Json> {
    map(
        delimited(
            pair(char('['), ws),
            separated_list0(char(','), json_value),
            pair(ws, char(']')),
        ),
        Json::Arr,
    )(i)
}

fn object(i: &str) -> IResult<&str, Json> {
    map(
        delimited(
            pair(char('{'), ws),
            separated_list0(
                char(','),
                separated_pair(delimited(ws, string, ws), char(':'), json_value),
            ),
            pair(ws, char('}')),
        ),
        |v: Vec<(&str, Json)>| Json::Obj(v.into_iter().map(|(k, val)| (json_str(k), val)).collect()),
    )(i)
}

pub fn parse(input: &str) -> Json {
    let (rest, out) = json_value(input).expect("nom json parse");
    assert!(
        rest.trim().is_empty(),
        "nom left input: {:?}",
        &rest[..rest.len().min(40)]
    );
    out
}
