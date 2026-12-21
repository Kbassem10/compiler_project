from .parse_tree import LeafNode, ParseNode
from .scoped_symbol_table import (
    ERROR_TYPE,
    SemanticSymbol,
    element_type,
    is_array_type,
    is_assignable,
    is_numeric,
)
from .token import Token
from .token_type import TokenType

CONCAT_TYPES = {"String", "int", "float", "boolean", "char"}
VALID_CHAR_ESCAPES = {"n", "t", "r", "\\", "'", '"', "0", "b", "f"}


def check_expression(analyzer, node: ParseNode) -> str:
    if not node.children:
        node.inferred_type = ERROR_TYPE
        return ERROR_TYPE

    child = node.children[0]
    if isinstance(child, ParseNode) and child.rule == "Comparison":
        result = _check_comparison(analyzer, child)
    else:
        result = _check_node(analyzer, child)

    node.inferred_type = result
    return result


def _check_node(analyzer, node: ParseNode | LeafNode) -> str:
    if isinstance(node, LeafNode):
        return _check_literal_or_ident(analyzer, node)

    if node.rule == "Expression":
        return check_expression(analyzer, node)
    if node.rule == "Comparison":
        return _check_comparison(analyzer, node)
    if node.rule == "Additive":
        return _check_additive(analyzer, node)
    if node.rule == "Multiplicative":
        return _check_multiplicative(analyzer, node)
    if node.rule == "Unary":
        return _check_unary(analyzer, node)
    if node.rule == "Postfix":
        return _check_postfix(analyzer, node)
    if node.rule == "Primary":
        return _check_primary(analyzer, node)

    node.inferred_type = ERROR_TYPE
    return ERROR_TYPE


def _check_comparison(analyzer, node: ParseNode) -> str:
    if not node.children:
        node.inferred_type = ERROR_TYPE
        return ERROR_TYPE

    left_type = _check_additive(analyzer, node.children[0])
    i = 1
    while i + 1 < len(node.children):
        op_leaf = node.children[i]
        right_type = _check_additive(analyzer, node.children[i + 1])
        if isinstance(op_leaf, LeafNode):
            left_type = _check_logop(analyzer, op_leaf.token, left_type, right_type)
        i += 2

    node.inferred_type = left_type
    return left_type


def _check_additive(analyzer, node: ParseNode) -> str:
    if not node.children:
        node.inferred_type = ERROR_TYPE
        return ERROR_TYPE

    left_type = _check_multiplicative(analyzer, node.children[0])
    i = 1
    while i + 1 < len(node.children):
        op_leaf = node.children[i]
        right_type = _check_multiplicative(analyzer, node.children[i + 1])
        if isinstance(op_leaf, LeafNode):
            left_type = _check_mathop(analyzer, op_leaf.token, left_type, right_type)
        i += 2

    node.inferred_type = left_type
    return left_type


def _check_multiplicative(analyzer, node: ParseNode) -> str:
    if not node.children:
        node.inferred_type = ERROR_TYPE
        return ERROR_TYPE

    left_type = _check_unary(analyzer, node.children[0])
    i = 1
    while i + 1 < len(node.children):
        op_leaf = node.children[i]
        right_type = _check_unary(analyzer, node.children[i + 1])
        if isinstance(op_leaf, LeafNode):
            left_type = _check_mathop(analyzer, op_leaf.token, left_type, right_type)
        i += 2

    node.inferred_type = left_type
    return left_type


def _check_unary(analyzer, node: ParseNode) -> str:
    if not node.children:
        node.inferred_type = ERROR_TYPE
        return ERROR_TYPE

    if len(node.children) == 2 and isinstance(node.children[0], LeafNode):
        op_tok = node.children[0].token
        inner_type = _check_unary(analyzer, node.children[1])
        if inner_type == ERROR_TYPE:
            node.inferred_type = ERROR_TYPE
            return ERROR_TYPE
        if is_numeric(inner_type):
            node.inferred_type = inner_type
            return inner_type
        analyzer.add_error(
            f"Semantic Error: Unary operator '{op_tok.lexeme}' requires a numeric operand, "
            f"but got {inner_type} at line {op_tok.line}, column {op_tok.column}.",
            op_tok.line,
            op_tok.column,
        )
        node.inferred_type = ERROR_TYPE
        return ERROR_TYPE

    result = _check_postfix(analyzer, node.children[0])
    node.inferred_type = result
    return result


def _check_postfix(analyzer, node: ParseNode) -> str:
    if not node.children:
        node.inferred_type = ERROR_TYPE
        return ERROR_TYPE

    primary = node.children[0]
    suffixes = node.children[1:]

    # Direct method call foo(...) starts with Primary(IDENTIFIER) followed by CallSuffix
    if (
        suffixes
        and isinstance(primary, ParseNode)
        and primary.rule == "Primary"
        and len(primary.children) == 1
        and isinstance(primary.children[0], LeafNode)
        and primary.children[0].token.type is TokenType.IDENTIFIER
        and isinstance(suffixes[0], ParseNode)
        and suffixes[0].rule == "CallSuffix"
    ):
        ident_leaf = primary.children[0]
        call_suffix = suffixes[0]
        current_type, matched = _check_method_call(
            analyzer, None, ident_leaf.token, call_suffix
        )
        ident_leaf.inferred_type = current_type
        primary.inferred_type = current_type
        call_suffix.inferred_type = current_type
        if matched is not None:
            ref = matched.ref_id()
            ident_leaf.symbol_ref = ref
            primary.symbol_ref = ref
            call_suffix.symbol_ref = ref
        suffixes = suffixes[1:]
    else:
        current_type = _check_primary(analyzer, primary)

    for suffix in suffixes:
        if not isinstance(suffix, ParseNode):
            continue
        if suffix.rule == "IndexSuffix":
            current_type = _check_index_suffix(analyzer, current_type, suffix)
        elif suffix.rule == "MemberSuffix":
            current_type = _check_member_suffix(analyzer, current_type, suffix)
        elif suffix.rule == "CallSuffix":
            # Calling a non-method value (e.g. a[0]()): still check args, then report error
            _eval_arg_list(analyzer, suffix)
            if current_type != ERROR_TYPE:
                tok = suffix.first_token()
                line = tok.line if tok else 1
                col = tok.column if tok else 1
                analyzer.add_error(
                    f"Semantic Error: Cannot call expression of type '{current_type}' "
                    f"at line {line}, column {col}.",
                    line,
                    col,
                )
            current_type = ERROR_TYPE
            suffix.inferred_type = ERROR_TYPE

    node.inferred_type = current_type
    return current_type


def _check_primary(analyzer, node: ParseNode) -> str:
    if not node.children:
        node.inferred_type = ERROR_TYPE
        return ERROR_TYPE

    if len(node.children) == 1 and isinstance(node.children[0], LeafNode):
        leaf = node.children[0]
        result = _check_literal_or_ident(analyzer, leaf)
        node.inferred_type = result
        node.symbol_ref = leaf.symbol_ref
        return result

    # Parenthesized expression: ( Expression )
    for child in node.children:
        if isinstance(child, ParseNode) and child.rule == "Expression":
            result = check_expression(analyzer, child)
            node.inferred_type = result
            return result

    node.inferred_type = ERROR_TYPE
    return ERROR_TYPE


def _check_literal_or_ident(analyzer, leaf: LeafNode) -> str:
    tok = leaf.token

    if tok.type is TokenType.NUMBER:
        t = "float" if "." in tok.lexeme else "int"
        leaf.inferred_type = t
        return t

    if tok.type is TokenType.BOOLEAN and tok.lexeme in ("true", "false"):
        leaf.inferred_type = "boolean"
        return "boolean"

    if tok.type is TokenType.STRING:
        if tok.lexeme.startswith('"'):
            leaf.inferred_type = "String"
            return "String"
        if _is_valid_char_literal(tok.lexeme):
            leaf.inferred_type = "char"
            return "char"
        analyzer.add_error(
            f"Semantic Error: Invalid character literal {tok.lexeme} "
            f"at line {tok.line}, column {tok.column}.",
            tok.line,
            tok.column,
        )
        leaf.inferred_type = ERROR_TYPE
        return ERROR_TYPE

    if tok.type is TokenType.IDENTIFIER:
        sym = analyzer.table.lookup(tok.lexeme)
        if sym is None:
            analyzer.add_error(
                f"Semantic Error: Undeclared variable '{tok.lexeme}' "
                f"at line {tok.line}, column {tok.column}.",
                tok.line,
                tok.column,
            )
            leaf.inferred_type = ERROR_TYPE
            return ERROR_TYPE
        leaf.inferred_type = sym.data_type
        leaf.symbol_ref = sym.ref_id()
        return sym.data_type

    leaf.inferred_type = ERROR_TYPE
    return ERROR_TYPE


def _is_valid_char_literal(lexeme: str) -> bool:
    if len(lexeme) < 3 or not (lexeme.startswith("'") and lexeme.endswith("'")):
        return False
    inner = lexeme[1:-1]
    if len(inner) == 1:
        return inner != "\\"
    if len(inner) == 2 and inner[0] == "\\":
        return inner[1] in VALID_CHAR_ESCAPES
    return False


def _check_index_suffix(analyzer, base_type: str, suffix: ParseNode) -> str:
    idx_expr = None
    for child in suffix.children:
        if isinstance(child, ParseNode) and child.rule == "Expression":
            idx_expr = child
            break

    if idx_expr is not None:
        idx_type = check_expression(analyzer, idx_expr)
        if idx_type != ERROR_TYPE and idx_type != "int":
            tok = idx_expr.first_token() or suffix.first_token()
            line = tok.line if tok else 1
            col = tok.column if tok else 1
            analyzer.add_error(
                f"Semantic Error: Array index must be int, but got {idx_type} "
                f"at line {line}, column {col}.",
                line,
                col,
            )

    if base_type == ERROR_TYPE:
        suffix.inferred_type = ERROR_TYPE
        return ERROR_TYPE

    if not is_array_type(base_type):
        tok = suffix.first_token()
        line = tok.line if tok else 1
        col = tok.column if tok else 1
        analyzer.add_error(
            f"Semantic Error: Cannot index non-array type '{base_type}' "
            f"at line {line}, column {col}.",
            line,
            col,
        )
        suffix.inferred_type = ERROR_TYPE
        return ERROR_TYPE

    elem = element_type(base_type) or ERROR_TYPE
    suffix.inferred_type = elem
    return elem


def _check_member_suffix(analyzer, recv_type: str, suffix: ParseNode) -> str:
    member_leaf = None
    has_call = False
    for child in suffix.children:
        if isinstance(child, LeafNode) and child.token.type is TokenType.IDENTIFIER:
            member_leaf = child
        elif isinstance(child, LeafNode) and child.token.type is TokenType.LPAR:
            has_call = True

    if member_leaf is None:
        suffix.inferred_type = ERROR_TYPE
        return ERROR_TYPE

    member_tok = member_leaf.token
    if has_call:
        if recv_type == ERROR_TYPE:
            _eval_arg_list(analyzer, suffix)
            member_leaf.inferred_type = ERROR_TYPE
            suffix.inferred_type = ERROR_TYPE
            return ERROR_TYPE
        ret_type, matched = _check_method_call(analyzer, recv_type, member_tok, suffix)
        member_leaf.inferred_type = ret_type
        suffix.inferred_type = ret_type
        if matched is not None:
            ref = matched.ref_id()
            member_leaf.symbol_ref = ref
            suffix.symbol_ref = ref
        return ret_type

    # Field / property access (e.g., ClassName.field or arr.length)
    if recv_type == ERROR_TYPE:
        member_leaf.inferred_type = ERROR_TYPE
        suffix.inferred_type = ERROR_TYPE
        return ERROR_TYPE

    if is_array_type(recv_type) and member_tok.lexeme == "length":
        member_leaf.inferred_type = "int"
        suffix.inferred_type = "int"
        return "int"

    class_scope = analyzer.table.get_class_scope(recv_type)
    if class_scope is not None:
        sym = class_scope.entries.get(member_tok.lexeme)
        if sym is not None and sym.kind == "field":
            member_leaf.inferred_type = sym.data_type
            member_leaf.symbol_ref = sym.ref_id()
            suffix.inferred_type = sym.data_type
            suffix.symbol_ref = sym.ref_id()
            return sym.data_type

    analyzer.add_error(
        f"Semantic Error: Undeclared member '{member_tok.lexeme}' on type '{recv_type}' "
        f"at line {member_tok.line}, column {member_tok.column}.",
        member_tok.line,
        member_tok.column,
    )
    member_leaf.inferred_type = ERROR_TYPE
    suffix.inferred_type = ERROR_TYPE
    return ERROR_TYPE


def _eval_arg_list(analyzer, suffix: ParseNode) -> list[tuple[str, ParseNode]]:
    arg_list = None
    for child in suffix.children:
        if isinstance(child, ParseNode) and child.rule == "ArgList":
            arg_list = child
            break
    if arg_list is None:
        return []

    args: list[tuple[str, ParseNode]] = []
    for child in arg_list.children:
        if isinstance(child, ParseNode) and child.rule == "Expression":
            args.append((check_expression(analyzer, child), child))
    return args


def _check_method_call(
    analyzer,
    class_name: str | None,
    method_tok: Token,
    suffix: ParseNode,
) -> tuple[str, SemanticSymbol | None]:
    args = _eval_arg_list(analyzer, suffix)
    arg_types = [t for t, _ in args]
    method_name = method_tok.lexeme

    candidates = analyzer.table.lookup_method(class_name, method_name)
    if not candidates:
        analyzer.add_error(
            f"Semantic Error: Undeclared method '{method_name}' "
            f"at line {method_tok.line}, column {method_tok.column}.",
            method_tok.line,
            method_tok.column,
        )
        return ERROR_TYPE, None

    # Prefer exact match first, then widening-compatible match (e.g. int -> float)
    for sym in candidates:
        params = sym.param_types or []
        if len(params) == len(arg_types) and all(
            a == ERROR_TYPE or p == a for p, a in zip(params, arg_types)
        ):
            return sym.return_type or sym.data_type, sym

    for sym in candidates:
        params = sym.param_types or []
        if len(params) == len(arg_types) and all(
            is_assignable(p, a) for p, a in zip(params, arg_types)
        ):
            return sym.return_type or sym.data_type, sym

    # No matching overload: report the clearest mismatch
    same_arity = [sym for sym in candidates if len(sym.param_types or []) == len(arg_types)]
    if same_arity:
        expected_params = same_arity[0].param_types or []
        for idx, (p_type, (a_type, arg_node)) in enumerate(zip(expected_params, args)):
            if not is_assignable(p_type, a_type):
                tok = arg_node.first_token() or method_tok
                analyzer.add_error(
                    f"Semantic Error: Argument {idx + 1} of method '{method_name}' expects "
                    f"{p_type}, but got {a_type} at line {tok.line}, column {tok.column}.",
                    tok.line,
                    tok.column,
                )
                break
    else:
        expected_count = len(candidates[0].param_types or [])
        analyzer.add_error(
            f"Semantic Error: Method '{method_name}' expects {expected_count} argument(s), "
            f"but got {len(arg_types)} at line {method_tok.line}, column {method_tok.column}.",
            method_tok.line,
            method_tok.column,
        )

    return ERROR_TYPE, None


def _check_mathop(analyzer, op_tok: Token, left: str, right: str) -> str:
    if left == ERROR_TYPE or right == ERROR_TYPE:
        return ERROR_TYPE

    op = op_tok.lexeme
    if is_numeric(left) and is_numeric(right):
        return "float" if "float" in (left, right) else "int"

    # '+' also supports String concatenation with String or primitive types
    if op == "+":
        if (left == "String" and right in CONCAT_TYPES) or (
            right == "String" and left in CONCAT_TYPES
        ):
            return "String"

    analyzer.add_error(
        f"Semantic Error: Operator '{op}' cannot be applied to {left} and {right} "
        f"at line {op_tok.line}, column {op_tok.column}.",
        op_tok.line,
        op_tok.column,
    )
    return ERROR_TYPE


def _check_logop(analyzer, op_tok: Token, left: str, right: str) -> str:
    if left == ERROR_TYPE or right == ERROR_TYPE:
        return ERROR_TYPE

    op = op_tok.lexeme
    if op in ("<", ">", "<=", ">="):
        if is_numeric(left) and is_numeric(right):
            return "boolean"
        analyzer.add_error(
            f"Semantic Error: Operator '{op}' requires numeric operands, "
            f"but got {left} and {right} at line {op_tok.line}, column {op_tok.column}.",
            op_tok.line,
            op_tok.column,
        )
        return ERROR_TYPE

    # Equality operators (==, !=) accept compatible numeric types or identical non-void types
    if (is_numeric(left) and is_numeric(right)) or (left == right and left != "void"):
        return "boolean"

    analyzer.add_error(
        f"Semantic Error: Operator '{op}' cannot compare {left} and {right} "
        f"at line {op_tok.line}, column {op_tok.column}.",
        op_tok.line,
        op_tok.column,
    )
    return ERROR_TYPE
