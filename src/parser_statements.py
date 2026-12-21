from .parse_tree import LeafNode, ParseNode
from .parser import Parser
from .token_type import TokenType


def parse_block(parser: Parser) -> ParseNode:
    block = ParseNode("Block")
    lcur = parser.expect(TokenType.LCUR, "{")
    if lcur:
        block.add(lcur)
    else:
        return block

    block.add(parse_stmt_list(parser))

    rcur = parser.expect(TokenType.RCUR, "}")
    if rcur:
        block.add(rcur)
    return block


def parse_stmt_list(parser: Parser) -> ParseNode:
    stmt_list = ParseNode("StmtList")
    while not parser.is_at_end() and not parser.check(TokenType.RCUR):
        if parser.check(TokenType.CLASS):
            # Likely missing '}' before next class
            break
        stmt_list.add(parse_statement(parser))
    return stmt_list


def parse_statement(parser: Parser) -> ParseNode:
    stmt = ParseNode("Statement")
    tok = parser.peek()

    if tok.type is TokenType.LCUR:
        stmt.add(parse_block(parser))
        return stmt

    if tok.type is TokenType.IF:
        stmt.add(parse_if_stmt(parser))
        return stmt

    if tok.type is TokenType.WHILE:
        stmt.add(parse_while_stmt(parser))
        return stmt

    if tok.type is TokenType.FOR:
        stmt.add(parse_for_stmt(parser))
        return stmt

    if tok.type is TokenType.RETURN:
        stmt.add(parse_return_stmt(parser))
        semi = _expect_semicolon_or_recover(parser)
        if semi:
            stmt.add(semi)
        return stmt

    if parser.is_base_type(tok):
        stmt.add(parse_var_decl(parser))
        semi = _expect_semicolon_or_recover(parser)
        if semi:
            stmt.add(semi)
        return stmt

    # Either AssignStmt (x = expr or arr[i] = expr) or ExprStmt
    if _looks_like_assign(parser):
        stmt.add(parse_assign_stmt(parser))
        semi = _expect_semicolon_or_recover(parser)
        if semi:
            stmt.add(semi)
        return stmt

    if _can_start_expression(tok):
        stmt.add(parse_expr_stmt(parser))
        semi = _expect_semicolon_or_recover(parser)
        if semi:
            stmt.add(semi)
        return stmt

    # Unexpected token at start of statement -> panic-mode recovery
    parser.error("statement")
    if not parser.is_at_end() and not parser.check(TokenType.RCUR):
        parser.advance()
        parser.synchronize()
    return stmt


def parse_var_decl(parser: Parser) -> ParseNode:
    node = ParseNode("VarDecl")
    node.add(parser.parse_type())

    ident = parser.expect(TokenType.IDENTIFIER, "identifier")
    if ident:
        node.add(ident)

    if parser.check(TokenType.ASSIGN):
        node.add(LeafNode(parser.advance()))
        node.add(parser.parse_expression())

    return node


def parse_assign_stmt(parser: Parser) -> ParseNode:
    node = ParseNode("AssignStmt")
    ident = parser.expect(TokenType.IDENTIFIER, "identifier")
    if ident:
        node.add(ident)

    if parser.check(TokenType.LSQU):
        node.add(LeafNode(parser.advance()))
        node.add(parser.parse_expression())
        rsqu = parser.expect(TokenType.RSQU, "]")
        if rsqu:
            node.add(rsqu)

    assign = parser.expect(TokenType.ASSIGN, "=")
    if assign:
        node.add(assign)

    node.add(parser.parse_expression())
    return node


def parse_expr_stmt(parser: Parser) -> ParseNode:
    node = ParseNode("ExprStmt")
    expr = parser.parse_expression()
    node.add(expr)

    # Only x or x[i] can be assigned to, so things like "5 = x" or "f() = 1" end up here
    if parser.check(TokenType.ASSIGN):
        parser.error("assignment target", expr.first_token())
        node.add(LeafNode(parser.advance()))
        node.add(parser.parse_expression())
    return node


def parse_return_stmt(parser: Parser) -> ParseNode:
    node = ParseNode("ReturnStmt")
    ret = parser.expect(TokenType.RETURN, "return")
    if ret:
        node.add(ret)

    if not parser.check(TokenType.SEMICOLON) and not parser.is_at_end() and not parser.check(TokenType.RCUR):
        node.add(parser.parse_expression())

    return node


def parse_if_stmt(parser: Parser) -> ParseNode:
    node = ParseNode("IfStmt")
    if_tok = parser.expect(TokenType.IF, "if")
    if if_tok:
        node.add(if_tok)

    lpar = parser.expect(TokenType.LPAR, "(")
    if lpar:
        node.add(lpar)

    if parser.check(TokenType.RPAR):
        parser.error("expression")
    else:
        node.add(parser.parse_expression())

    rpar = parser.expect(TokenType.RPAR, ")")
    if rpar:
        node.add(rpar)
    else:
        parser.synchronize({TokenType.RPAR, TokenType.LCUR})
        if parser.check(TokenType.RPAR):
            node.add(LeafNode(parser.advance()))

    node.add(parse_statement(parser))

    # Dangling-else binds greedily to the nearest unmatched 'if'
    if parser.check(TokenType.ELSE):
        node.add(LeafNode(parser.advance()))
        node.add(parse_statement(parser))

    return node


def parse_while_stmt(parser: Parser) -> ParseNode:
    node = ParseNode("WhileStmt")
    while_tok = parser.expect(TokenType.WHILE, "while")
    if while_tok:
        node.add(while_tok)

    lpar = parser.expect(TokenType.LPAR, "(")
    if lpar:
        node.add(lpar)

    if parser.check(TokenType.RPAR):
        parser.error("expression")
    else:
        node.add(parser.parse_expression())

    rpar = parser.expect(TokenType.RPAR, ")")
    if rpar:
        node.add(rpar)
    else:
        parser.synchronize({TokenType.RPAR, TokenType.LCUR})
        if parser.check(TokenType.RPAR):
            node.add(LeafNode(parser.advance()))

    node.add(parse_statement(parser))
    return node


def parse_for_stmt(parser: Parser) -> ParseNode:
    node = ParseNode("ForStmt")
    for_tok = parser.expect(TokenType.FOR, "for")
    if for_tok:
        node.add(for_tok)

    lpar = parser.expect(TokenType.LPAR, "(")
    if lpar:
        node.add(lpar)

    node.add(parse_for_init(parser))

    semi1 = parser.expect(TokenType.SEMICOLON, ";")
    if semi1:
        node.add(semi1)
    else:
        parser.synchronize({TokenType.RPAR})

    # Optional condition expression
    if not parser.check(TokenType.SEMICOLON) and not parser.check(TokenType.RPAR) and not parser.is_at_end():
        node.add(parser.parse_expression())

    semi2 = parser.expect(TokenType.SEMICOLON, ";")
    if semi2:
        node.add(semi2)
    else:
        parser.synchronize({TokenType.RPAR})

    node.add(parse_for_update(parser))

    rpar = parser.expect(TokenType.RPAR, ")")
    if rpar:
        node.add(rpar)
    else:
        parser.synchronize({TokenType.RPAR, TokenType.LCUR})
        if parser.check(TokenType.RPAR):
            node.add(LeafNode(parser.advance()))

    node.add(parse_statement(parser))
    return node


def parse_for_init(parser: Parser) -> ParseNode:
    node = ParseNode("ForInit")
    if parser.check(TokenType.SEMICOLON) or parser.is_at_end():
        return node

    if parser.is_base_type(parser.peek()):
        node.add(parse_var_decl(parser))
    elif _looks_like_assign(parser):
        node.add(parse_assign_stmt(parser))
    elif _can_start_expression(parser.peek()):
        node.add(parse_expr_stmt(parser))
    else:
        parser.error("for initialization")
    return node


def parse_for_update(parser: Parser) -> ParseNode:
    node = ParseNode("ForUpdate")
    if parser.check(TokenType.RPAR) or parser.is_at_end():
        return node

    if _looks_like_assign(parser):
        node.add(parse_assign_stmt(parser))
    elif _can_start_expression(parser.peek()):
        node.add(parse_expr_stmt(parser))
    else:
        parser.error("for update")
    return node


def _looks_like_assign(parser: Parser) -> bool:
    if not parser.check(TokenType.IDENTIFIER):
        return False
    nxt = parser.peek_next()
    if nxt.type is TokenType.ASSIGN:
        return True
    if nxt.type is not TokenType.LSQU:
        return False

    # Scan ahead past balanced [...] to see if '=' immediately follows
    idx = parser.pos + 2
    depth = 1
    while idx < len(parser.tokens) and depth > 0:
        t = parser.tokens[idx].type
        if t is TokenType.LSQU:
            depth += 1
        elif t is TokenType.RSQU:
            depth -= 1
        elif t in (TokenType.SEMICOLON, TokenType.EOF):
            return False
        idx += 1
    return idx < len(parser.tokens) and parser.tokens[idx].type is TokenType.ASSIGN


def _can_start_expression(tok) -> bool:
    if tok.type in (
        TokenType.IDENTIFIER,
        TokenType.NUMBER,
        TokenType.STRING,
        TokenType.LPAR,
    ):
        return True
    if tok.type is TokenType.BOOLEAN and tok.lexeme in ("true", "false"):
        return True
    if tok.type is TokenType.MATHOP and tok.lexeme in ("+", "-"):
        return True
    return False


def _expect_semicolon_or_recover(parser: Parser) -> LeafNode | None:
    if parser.check(TokenType.SEMICOLON):
        return LeafNode(parser.advance())
    parser.error(";")
    parser.synchronize()
    return None