// Adapted from chumsky 0.9.3's examples/json.rs (MIT, see rust/NOTICE).
use chumsky::prelude::*;

use harness::Json;

fn parser() -> impl Parser<char, Json, Error = Simple<char>> {
    recursive(|value| {
        let frac = just('.').chain(text::digits(10));
        let exp = just('e')
            .or(just('E'))
            .chain(just('+').or(just('-')).or_not())
            .chain::<char, _, _>(text::digits(10));
        let number = just('-')
            .or_not()
            .chain::<char, _, _>(text::int(10))
            .chain::<char, _, _>(frac.or_not().flatten())
            .chain::<char, _, _>(exp.or_not().flatten())
            .collect::<String>()
            .map(|s| Json::Num(s.parse().unwrap()))
            .padded();

        // Real JSON unescaping (matching `harness::json_str`): each escape maps
        // to its actual char, so `Json::Str` is byte-identical to every row.
        let hex4 = filter(|c: &char| c.is_ascii_hexdigit())
            .repeated()
            .exactly(4)
            .collect::<String>()
            .map(|h| u32::from_str_radix(&h, 16).unwrap());
        // As in `harness::json_str`: a surrogate pair is one char, a
        // lone surrogate U+FFFD.
        let pair = hex4
            .clone()
            .then_ignore(just('\\'))
            .then_ignore(just('u'))
            .then(hex4.clone())
            .try_map(|(hi, lo), span| {
                harness::surrogate_pair(hi, lo).ok_or_else(|| Simple::custom(span, "not a surrogate pair"))
            });
        let unicode = hex4
            .clone()
            .try_map(|unit, span| char::from_u32(unit).ok_or_else(|| Simple::custom(span, "a surrogate")))
            .or(pair)
            .or(hex4.to('\u{FFFD}'));
        let escape = just('\\').ignore_then(choice((
            just('"').to('"'),
            just('\\').to('\\'),
            just('/').to('/'),
            just('b').to('\u{08}'),
            just('f').to('\u{0C}'),
            just('n').to('\n'),
            just('r').to('\r'),
            just('t').to('\t'),
            just('u').ignore_then(unicode),
        )));
        let string = just('"')
            .ignore_then(filter(|c| *c != '"' && *c != '\\').or(escape).repeated())
            .then_ignore(just('"'))
            .collect::<String>()
            .padded();

        let array = value
            .clone()
            .separated_by(just(','))
            .allow_trailing()
            .delimited_by(just('[').padded(), just(']').padded())
            .map(Json::Arr);

        let member = string.clone().then_ignore(just(':').padded()).then(value.clone());
        let object = member
            .separated_by(just(','))
            .allow_trailing()
            .delimited_by(just('{').padded(), just('}').padded())
            .map(Json::Obj);

        choice((
            text::keyword("null").to(Json::Null).padded(),
            text::keyword("true").to(Json::Bool(true)).padded(),
            text::keyword("false").to(Json::Bool(false)).padded(),
            number,
            string.map(Json::Str),
            array,
            object,
        ))
    })
    .then_ignore(end())
}

pub fn make() -> impl Parser<char, Json, Error = Simple<char>> {
    parser()
}

pub fn run<P: Parser<char, Json, Error = Simple<char>>>(p: &P, input: &str) -> Json {
    p.parse(input).expect("chumsky json parse")
}
