lalrpop_util::lalrpop_mod!(#[allow(clippy::all, dead_code, unused_variables)] pub builtin, "/bin/lalrpop/calc.rs");
lalrpop_util::lalrpop_mod!(#[allow(clippy::all, dead_code, unused_variables)] pub with_logos, "/bin/lalrpop/calc_logos.rs");

use logos::Logos;

pub fn parse_builtin(p: &builtin::CalcParser, input: &str) -> f64 {
    p.parse(input).expect("lalrpop calc parse")
}

// logos DFA lexer feeding the same lalrpop LR(1) grammar via its external-token
// API — a FAIR peer that sidesteps lalrpop's built-in per-token-regex lexer.
#[derive(Logos, Clone, Debug, PartialEq)]
#[logos(skip r"[ \t\r\n]+")]
pub enum Tok {
    #[token("+")]
    Plus,
    #[token("-")]
    Minus,
    #[token("*")]
    Star,
    #[token("/")]
    Slash,
    #[token("=")]
    Eq,
    #[token("(")]
    LParen,
    #[token(")")]
    RParen,
    #[regex(r"([0-9]+(\.[0-9]*)?|\.[0-9]+)([eE][+-]?[0-9]+)?", |lex| lex.slice().parse::<f64>().ok())]
    Num(f64),
    #[regex(r"[a-zA-Z_][a-zA-Z0-9_]*")]
    Ident,
}

pub fn parse_logos(p: &with_logos::CalcParser, input: &str) -> f64 {
    let toks = Tok::lexer(input)
        .spanned()
        .map(|(res, span)| res.map(|t| (span.start, t, span.end)).map_err(|_| ()));
    p.parse(toks).expect("lalrpop+logos calc parse")
}
