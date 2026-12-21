from .parse_tree import ParseNode
from .scoped_symbol_table import (
    ERROR_TYPE,
    SemanticSymbol,
    element_type,
    is_assignable,
)
from .semantic_analyzer import (
    SemanticAnalyzer,
    extract_type_name,
    find_child,
    find_children,
    find_leaf,
)
from .token_type import TokenType


def check_method_body(
    analyzer: SemanticAnalyzer,
    method_node: ParseNode,
    block_node: ParseNode,
    method_sym: SemanticSymbol,
) -> None:
    # Method scope is already active (entered in SemanticAnalyzer._check_method)
    definitely_returns = check_block(analyzer, block_node, new_scope=False)

    ret_type = method_sym.return_type or "void"
    if ret_type != "void" and ret_type != ERROR_TYPE and not definitely_returns:
        analyzer.add_error(
            f"Semantic Error: Method '{method_sym.name}' with return type '{ret_type}' "
            f"must return a value on all control-flow paths "
            f"at line {method_sym.line}, column {method_sym.column}.",
            method_sym.line,
            method_sym.column,
        )


def check_block(analyzer: SemanticAnalyzer, block_node: ParseNode, new_scope: bool = True) -> bool:
    if new_scope:
        analyzer.table.enter_scope(analyzer.next_block_name(), "block")

    stmt_list = find_child(block_node, "StmtList")
    returns = check_stmt_list(analyzer, stmt_list) if stmt_list is not None else False

    if new_scope:
        analyzer.table.exit_scope()
    return returns


def check_stmt_list(analyzer: SemanticAnalyzer, stmt_list: ParseNode) -> bool:
    definitely_returns = False
    for stmt in find_children(stmt_list, "Statement"):
        if check_statement(analyzer, stmt):
            definitely_returns = True
    return definitely_returns


def check_statement(analyzer: SemanticAnalyzer, stmt_node: ParseNode) -> bool:
    for child in stmt_node.children:
        if not isinstance(child, ParseNode):
            continue
        if child.rule == "Block":
            return check_block(analyzer, child, new_scope=True)
        if child.rule == "VarDecl":
            check_var_decl(analyzer, child)
            return False
        if child.rule == "AssignStmt":
            check_assign_stmt(analyzer, child)
            return False
        if child.rule == "ExprStmt":
            check_expr_stmt(analyzer, child)
            return False
        if child.rule == "ReturnStmt":
            check_return_stmt(analyzer, child)
            return True
        if child.rule == "IfStmt":
            return check_if_stmt(analyzer, child)
        if child.rule == "WhileStmt":
            return check_while_stmt(analyzer, child)
        if child.rule == "ForStmt":
            return check_for_stmt(analyzer, child)
    return False


def check_var_decl(analyzer: SemanticAnalyzer, node: ParseNode) -> None:
    type_node = find_child(node, "Type")
    ident_leaf = find_leaf(node, TokenType.IDENTIFIER)
    if ident_leaf is None:
        return

    declared_type = extract_type_name(type_node)
    tok = ident_leaf.token
    init_expr = find_child(node, "Expression")

    # Check initializer before defining so `int x = x;` sees the outer scope (or undeclared)
    init_type = analyzer.check_expression(init_expr) if init_expr is not None else None

    sym = SemanticSymbol(
        name=tok.lexeme,
        kind="variable",
        data_type=declared_type,
        scope_name=analyzer.table.current.name,
        line=tok.line,
        column=tok.column,
    )
    existing = analyzer.table.define(sym)
    if existing is not None:
        analyzer.add_error(
            f"Semantic Error: Variable '{tok.lexeme}' is already declared in this scope "
            f"at line {tok.line}, column {tok.column} (first declared at line {existing.line}).",
            tok.line,
            tok.column,
        )
    else:
        node.inferred_type = declared_type
        ident_leaf.inferred_type = declared_type
        ident_leaf.symbol_ref = sym.ref_id()

    if init_type is not None and not is_assignable(declared_type, init_type):
        analyzer.add_error(
            f"Semantic Error: Type mismatch at line {tok.line}, column {tok.column}. "
            f"Variable '{tok.lexeme}' is declared as {declared_type}, "
            f"but a {init_type} value was provided.",
            tok.line,
            tok.column,
        )


def check_assign_stmt(analyzer: SemanticAnalyzer, node: ParseNode) -> None:
    ident_leaf = find_leaf(node, TokenType.IDENTIFIER)
    if ident_leaf is None:
        return

    tok = ident_leaf.token
    exprs = find_children(node, "Expression")
    is_indexed = find_leaf(node, TokenType.LSQU) is not None

    if is_indexed:
        index_expr = exprs[0] if len(exprs) >= 1 else None
        rhs_expr = exprs[1] if len(exprs) >= 2 else None
    else:
        index_expr = None
        rhs_expr = exprs[0] if len(exprs) >= 1 else None

    sym = analyzer.table.lookup(tok.lexeme)
    if sym is None:
        analyzer.add_error(
            f"Semantic Error: Undeclared variable '{tok.lexeme}' "
            f"at line {tok.line}, column {tok.column}.",
            tok.line,
            tok.column,
        )
        lhs_type = ERROR_TYPE
        ident_leaf.inferred_type = ERROR_TYPE
    elif sym.kind not in ("variable", "parameter", "field"):
        analyzer.add_error(
            f"Semantic Error: Cannot assign to {sym.kind} '{tok.lexeme}' "
            f"at line {tok.line}, column {tok.column}.",
            tok.line,
            tok.column,
        )
        lhs_type = ERROR_TYPE
        ident_leaf.inferred_type = ERROR_TYPE
    else:
        lhs_type = sym.data_type
        ident_leaf.inferred_type = sym.data_type
        ident_leaf.symbol_ref = sym.ref_id()

    if is_indexed:
        if index_expr is not None:
            idx_type = analyzer.check_expression(index_expr)
            if idx_type != ERROR_TYPE and idx_type != "int":
                idx_tok = index_expr.first_token() or tok
                analyzer.add_error(
                    f"Semantic Error: Array index must be of type 'int', but got '{idx_type}' "
                    f"at line {idx_tok.line}, column {idx_tok.column}.",
                    idx_tok.line,
                    idx_tok.column,
                )

        if lhs_type != ERROR_TYPE:
            elem = element_type(lhs_type)
            if elem is None:
                analyzer.add_error(
                    f"Semantic Error: Cannot index non-array variable '{tok.lexeme}' "
                    f"of type '{lhs_type}' at line {tok.line}, column {tok.column}.",
                    tok.line,
                    tok.column,
                )
                lhs_type = ERROR_TYPE
            else:
                lhs_type = elem

    if rhs_expr is not None:
        rhs_type = analyzer.check_expression(rhs_expr)
        if not is_assignable(lhs_type, rhs_type):
            if is_indexed:
                analyzer.add_error(
                    f"Semantic Error: Type mismatch at line {tok.line}, column {tok.column}. "
                    f"Array element of '{tok.lexeme}' has type {lhs_type}, "
                    f"but a {rhs_type} value was provided.",
                    tok.line,
                    tok.column,
                )
            else:
                analyzer.add_error(
                    f"Semantic Error: Type mismatch at line {tok.line}, column {tok.column}. "
                    f"Variable '{tok.lexeme}' is declared as {lhs_type}, "
                    f"but a {rhs_type} value was provided.",
                    tok.line,
                    tok.column,
                )

    node.inferred_type = lhs_type


def check_expr_stmt(analyzer: SemanticAnalyzer, node: ParseNode) -> None:
    expr_node = find_child(node, "Expression")
    if expr_node is not None:
        node.inferred_type = analyzer.check_expression(expr_node)


def check_return_stmt(analyzer: SemanticAnalyzer, node: ParseNode) -> None:
    ret_leaf = find_leaf(node, TokenType.RETURN)
    tok = ret_leaf.token if ret_leaf is not None else node.first_token()
    line = tok.line if tok is not None else 1
    col = tok.column if tok is not None else 1

    method = analyzer.current_method
    if method is None:
        return

    expected = method.return_type or "void"
    expr_node = find_child(node, "Expression")

    if expected == "void":
        if expr_node is not None:
            analyzer.check_expression(expr_node)
            analyzer.add_error(
                f"Semantic Error: Void method '{method.name}' cannot return a value "
                f"at line {line}, column {col}.",
                line,
                col,
            )
        node.inferred_type = "void"
        return

    if expr_node is None:
        analyzer.add_error(
            f"Semantic Error: Missing return value in method '{method.name}' "
            f"expecting '{expected}' at line {line}, column {col}.",
            line,
            col,
        )
        node.inferred_type = ERROR_TYPE
        return

    expr_type = analyzer.check_expression(expr_node)
    if not is_assignable(expected, expr_type):
        analyzer.add_error(
            f"Semantic Error: Return type mismatch in method '{method.name}' "
            f"at line {line}, column {col}. Expected '{expected}', but got '{expr_type}'.",
            line,
            col,
        )
    node.inferred_type = expr_type


def _check_condition(analyzer: SemanticAnalyzer, cond_expr: ParseNode | None, keyword: str, fallback_node: ParseNode) -> None:
    if cond_expr is None:
        return
    cond_type = analyzer.check_expression(cond_expr)
    if cond_type != ERROR_TYPE and cond_type != "boolean":
        tok = cond_expr.first_token() or fallback_node.first_token()
        line = tok.line if tok is not None else 1
        col = tok.column if tok is not None else 1
        analyzer.add_error(
            f"Semantic Error: Condition in '{keyword}' statement must be of type 'boolean', "
            f"but got '{cond_type}' at line {line}, column {col}.",
            line,
            col,
        )


def check_if_stmt(analyzer: SemanticAnalyzer, node: ParseNode) -> bool:
    cond_expr = find_child(node, "Expression")
    _check_condition(analyzer, cond_expr, "if", node)

    stmts = find_children(node, "Statement")
    then_returns = check_statement(analyzer, stmts[0]) if len(stmts) >= 1 else False
    else_returns = check_statement(analyzer, stmts[1]) if len(stmts) >= 2 else False
    return then_returns and else_returns


def check_while_stmt(analyzer: SemanticAnalyzer, node: ParseNode) -> bool:
    cond_expr = find_child(node, "Expression")
    _check_condition(analyzer, cond_expr, "while", node)

    body = find_child(node, "Statement")
    if body is not None:
        check_statement(analyzer, body)
    return False


def check_for_stmt(analyzer: SemanticAnalyzer, node: ParseNode) -> bool:
    # Isolate any loop-header variable so it goes out of scope right after the loop
    analyzer.table.enter_scope(analyzer.next_block_name(), "block")

    for_init = find_child(node, "ForInit")
    if for_init is not None:
        for child in for_init.children:
            if not isinstance(child, ParseNode):
                continue
            if child.rule == "VarDecl":
                check_var_decl(analyzer, child)
            elif child.rule == "AssignStmt":
                check_assign_stmt(analyzer, child)
            elif child.rule == "ExprStmt":
                check_expr_stmt(analyzer, child)

    cond_expr = find_child(node, "Expression")
    _check_condition(analyzer, cond_expr, "for", node)

    for_update = find_child(node, "ForUpdate")
    if for_update is not None:
        for child in for_update.children:
            if not isinstance(child, ParseNode):
                continue
            if child.rule == "AssignStmt":
                check_assign_stmt(analyzer, child)
            elif child.rule == "ExprStmt":
                check_expr_stmt(analyzer, child)

    body = find_child(node, "Statement")
    if body is not None:
        check_statement(analyzer, body)

    analyzer.table.exit_scope()
    return False
