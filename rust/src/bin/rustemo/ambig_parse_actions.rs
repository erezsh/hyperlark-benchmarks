//! The actions of ambig_parse.rustemo: each node's bracketing.
use super::ambig_parse::{Context, TokenKind};
use harness::Expr;
use rustemo::Token as BaseToken;
pub type Input = str;
pub type Ctx<'i> = Context<'i, Input>;
pub type Token<'i> = BaseToken<'i, Input, TokenKind>;
pub type Num = i64;
pub fn num(_ctx: &Ctx, token: Token) -> Num {
    token.value.parse().unwrap()
}
pub type E = Expr;
pub fn e_add(_ctx: &Ctx, left: E, right: E) -> E {
    Expr::op('+', left, right)
}
pub fn e_mul(_ctx: &Ctx, left: E, right: E) -> E {
    Expr::op('*', left, right)
}
pub fn e_num(_ctx: &Ctx, num: Num) -> E {
    Expr::Num(num)
}
