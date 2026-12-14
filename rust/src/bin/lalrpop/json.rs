// The lalrpop LR(1) JSON peer — builds the same native `Json` value tree as every
// other JSON comparator, in its reduce actions. Two rows, as for calc:
// `builtin-lexer` (lalrpop's per-token-regex lexer) and `logos-lexer` (a logos
// DFA via the external-token API), so the parser is measured apart from the lexer.
lalrpop_util::lalrpop_mod!(#[allow(clippy::all, dead_code, unused_variables)] pub builtin, "/bin/lalrpop/json.rs");
lalrpop_util::lalrpop_mod!(#[allow(clippy::all, dead_code, unused_variables)] pub with_logos, "/bin/lalrpop/json_logos.rs");

use logos::Logos;

use harness::Json;

pub fn parse_builtin(p: &builtin::JsonParser, input: &str) -> Json {
    p.parse(input).expect("lalrpop json parse")
}

#[derive(Logos, Clone, Debug, PartialEq)]
#[logos(skip r"[ \t\r\n]+")]
pub enum Tok {
    #[token("{")]
    LBrace,
    #[token("}")]
    RBrace,
    #[token("[")]
    LBrack,
    #[token("]")]
    RBrack,
    #[token(":")]
    Colon,
    #[token(",")]
    Comma,
    #[token("true")]
    True,
    #[token("false")]
    False,
    #[token("null")]
    Null,
    // The token carries the UNESCAPED string, so the grammar action just moves it.
    #[regex(r#""([^"\\]|\\.)*""#, |lex| harness::json_str(lex.slice()))]
    Str(String),
    #[regex(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?", |lex| lex.slice().parse::<f64>().ok())]
    Num(f64),
}

pub fn parse_logos(p: &with_logos::JsonParser, input: &str) -> Json {
    let toks = Tok::lexer(input)
        .spanned()
        .map(|(res, span)| res.map(|t| (span.start, t, span.end)).map_err(|_| ()));
    p.parse(toks).expect("lalrpop+logos json parse")
}
