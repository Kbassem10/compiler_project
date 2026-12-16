from .parse_tree import LeafNode, ParseNode
from .parser import Parser
from .token_type import TokenType


def parse_expression(parser: Parser) -> ParseNode:
    node = ParseNode("Expression")
    node.add(parse_comparison(parser))
    return node


def parse_comparison(parser: Parser) -> ParseNode:
    node = ParseNode("Comparison")
    node.add(parse_additive(parser))
    while parser.check(TokenType.LOGOP):
        node.add(LeafNode(parser.advance()))
        node.add(parse_additive(parser))
    return node


def parse_additive(parser: Parser) -> ParseNode:
    node = ParseNode("Additive")
    node.add(parse_multiplicative(parser))
    while parser.check(TokenType.MATHOP) and parser.peek().lexeme in ("+", "-"):
        node.add(LeafNode(parser.advance()))
        node.add(parse_multiplicative(parser))
    return node


def parse_multiplicative(parser: Parser) -> ParseNode:
    node = ParseNode("Multiplicative")
    node.add(parse_unary(parser))
    while parser.check(TokenType.MATHOP) and parser.peek().lexeme in ("*", "/"):
        node.add(LeafNode(parser.advance()))
        node.add(parse_unary(parser))
    return node


def parse_unary(parser: Parser) -> ParseNode:
    node = ParseNode("Unary")
    if parser.check(TokenType.MATHOP) and parser.peek().lexeme in ("+", "-"):
        node.add(LeafNode(parser.advance()))
        node.add(parse_unary(parser))
    else:
        node.add(parse_postfix(parser))
    return node


def parse_postfix(parser: Parser) -> ParseNode:
    node = ParseNode("Postfix")
    node.add(parse_primary(parser))
    while True:
        tok_type = parser.peek().type
        if tok_type is TokenType.LPAR:
            node.add(parse_call_suffix(parser))
        elif tok_type is TokenType.LSQU:
            node.add(parse_index_suffix(parser))
        elif tok_type is TokenType.DOT:
            node.add(parse_member_suffix(parser))
        else:
            break
    return node


def parse_call_suffix(parser: Parser) -> ParseNode:
    node = ParseNode("CallSuffix")
    lpar = parser.expect(TokenType.LPAR, "(")
    if lpar:
        node.add(lpar)
    node.add(parse_arg_list(parser))
    _expect_closing(parser, TokenType.RPAR, ")", node)
    return node


def parse_index_suffix(parser: Parser) -> ParseNode:
    node = ParseNode("IndexSuffix")
    lsqu = parser.expect(TokenType.LSQU, "[")
    if lsqu:
        node.add(lsqu)
    if parser.check(TokenType.RSQU):
        parser.error("expression")
    else:
        node.add(parse_expression(parser))
    _expect_closing(parser, TokenType.RSQU, "]", node)
    return node


def parse_member_suffix(parser: Parser) -> ParseNode:
    node = ParseNode("MemberSuffix")
    dot = parser.expect(TokenType.DOT, ".")
    if dot:
        node.add(dot)
    ident = parser.expect(TokenType.IDENTIFIER, "identifier")
    if ident:
        node.add(ident)
    if parser.check(TokenType.LPAR):
        node.add(LeafNode(parser.advance()))
        node.add(parse_arg_list(parser))
        _expect_closing(parser, TokenType.RPAR, ")", node)
    return node


def parse_arg_list(parser: Parser) -> ParseNode:
    node = ParseNode("ArgList")
    if (
        not parser.check(TokenType.RPAR)
        and not parser.is_at_end()
        and not parser.is_sync_token(parser.peek())
    ):
        node.add(parse_expression(parser))
        while parser.check(TokenType.COMMA):
            node.add(LeafNode(parser.advance()))
            node.add(parse_expression(parser))
    return node


def parse_primary(parser: Parser) -> ParseNode:
    node = ParseNode("Primary")
    tok = parser.peek()

    if tok.type in (TokenType.NUMBER, TokenType.STRING, TokenType.IDENTIFIER):
        node.add(LeafNode(parser.advance()))
        return node

    # Only "true" and "false" are literals; "boolean" is a type keyword
    if tok.type is TokenType.BOOLEAN and tok.lexeme in ("true", "false"):
        node.add(LeafNode(parser.advance()))
        return node

    if tok.type is TokenType.LPAR:
        node.add(LeafNode(parser.advance()))
        if parser.check(TokenType.RPAR):
            parser.error("expression")
        else:
            node.add(parse_expression(parser))
        _expect_closing(parser, TokenType.RPAR, ")", node)
        return node

    parser.error("expression")
    return node


def _expect_closing(parser: Parser, token_type: TokenType, expected: str, node: ParseNode) -> None:
    closing = parser.expect(token_type, expected)
    if closing:
        node.add(closing)
        return

    # Advance past stray tokens until the expected closer or a sync boundary (without consuming ';')
    stop_tokens = {TokenType.LCUR, TokenType.RPAR, TokenType.RSQU}
    while (
        not parser.is_at_end()
        and not parser.check(token_type)
        and not parser.is_sync_token(parser.peek(), stop_tokens)
    ):
        parser.advance()

    if parser.check(token_type):
        node.add(LeafNode(parser.advance()))
