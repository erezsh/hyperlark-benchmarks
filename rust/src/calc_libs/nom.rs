// Hand-written nom calc evaluator — the calc peer of `json_libs/nom.rs`. Same precedence
// as calc.lark (+/- below */), left-associative, unary minus, parens, variables
// = 1.0, and `NAME "=" sum` returns the sum. Folds inline to the f64 that
// inputs/expected.json has for each line.
use nom::branch::alt;
use nom::bytes::complete::{take_while, take_while1};
use nom::character::complete::{char, one_of, satisfy};
use nom::combinator::{map, opt, recognize};
use nom::multi::fold_many0;
use nom::sequence::{pair, preceded, terminated, tuple};
use nom::IResult;

fn ws(i: &str) -> IResult<&str, &str> {
    take_while(|c: char| c == ' ' || c == '\t' || c == '\r' || c == '\n')(i)
}

// Trailing-ws convention: every terminal eats the whitespace after it, so the
// entry point only skips leading ws once. `sym` is one punctuation token.
fn sym(c: char) -> impl Fn(&str) -> IResult<&str, char> {
    move |i| terminated(char(c), ws)(i)
}

fn digits(i: &str) -> IResult<&str, &str> {
    take_while1(|c: char| c.is_ascii_digit())(i)
}

// NUMBER, calc.lark's common.NUMBER (`1`, `1.`, `1.5`, `.5`, each with an
// optional exponent) -> its value.
fn number(i: &str) -> IResult<&str, f64> {
    let mantissa = alt((recognize(pair(digits, opt(pair(char('.'), opt(digits))))), recognize(pair(char('.'), digits))));
    let exponent = recognize(tuple((one_of("eE"), opt(one_of("+-")), digits)));
    map(terminated(recognize(pair(mantissa, opt(exponent))), ws), |s: &str| s.parse::<f64>().unwrap())(i)
}

// NAME (recognized; trailing ws eaten). Evaluates to 1.0 at the atom level.
fn name(i: &str) -> IResult<&str, &str> {
    terminated(
        recognize(pair(
            satisfy(|c| c.is_ascii_alphabetic() || c == '_'),
            take_while(|c: char| c.is_ascii_alphanumeric() || c == '_'),
        )),
        ws,
    )(i)
}

// atom := NUMBER | NAME(=1.0) | "(" sum ")" | "-" atom
fn atom(i: &str) -> IResult<&str, f64> {
    alt((
        number,
        map(name, |_| 1.0),
        preceded(sym('('), terminated(sum, sym(')'))),
        map(preceded(sym('-'), atom), |a| -a),
    ))(i)
}

// product := atom (("*" | "/") atom)*   — left-associative
fn product(i: &str) -> IResult<&str, f64> {
    let (i, first) = atom(i)?;
    fold_many0(pair(alt((sym('*'), sym('/'))), atom), move || first, |acc, (op, b)| {
        if op == '*' {
            acc * b
        } else {
            acc / b
        }
    })(i)
}

// sum := product (("+" | "-") product)*   — left-associative
fn sum(i: &str) -> IResult<&str, f64> {
    let (i, first) = product(i)?;
    fold_many0(pair(alt((sym('+'), sym('-'))), product), move || first, |acc, (op, b)| {
        if op == '+' {
            acc + b
        } else {
            acc - b
        }
    })(i)
}

// calc := (NAME "=")? sum   — the assignment prefix is discarded (assign_var
// returns the sum). Absent from this corpus, kept for grammar fidelity.
pub fn parse(input: &str) -> f64 {
    let (i, _) = ws(input).unwrap();
    let (i, _) = opt(terminated(name, sym('=')))(i).unwrap();
    let (rest, out) = sum(i).expect("nom calc parse");
    assert!(rest.trim().is_empty(), "nom calc left input: {:?}", &rest[..rest.len().min(40)]);
    out
}
