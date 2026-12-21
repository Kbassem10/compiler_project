from .parse_tree import LeafNode, ParseNode
from .scoped_symbol_table import ScopedSymbolTable, SemanticSymbol
from .semantic_analyzer import SemanticResult


def _format_symbol(sym: SemanticSymbol) -> str:
    if sym.kind == "method":
        params = ", ".join(sym.param_types or [])
        ret = sym.return_type or sym.data_type
        return (
            f"  Name: {sym.name}, Kind: {sym.kind}, Type: {sym.data_type}, "
            f"Params: ({params}), Returns: {ret}, Scope: {sym.scope_name}, "
            f"Location: {sym.line}:{sym.column}"
        )
    return (
        f"  Name: {sym.name}, Kind: {sym.kind}, Type: {sym.data_type}, "
        f"Scope: {sym.scope_name}, Location: {sym.line}:{sym.column}"
    )


def format_scoped_symbol_table(table: ScopedSymbolTable) -> str:
    lines = ["Symbol Table"]
    for scope in table.all_scopes:
        if scope.parent is None:
            header = f"Scope: {scope.name} ({scope.kind})"
        else:
            header = f"Scope: {scope.name} ({scope.kind}, parent: {scope.parent.name})"
        lines.append(header)

        if not scope.entries:
            lines.append("  (empty)")
        else:
            for sym in scope.entries.values():
                lines.append(_format_symbol(sym))
    return "\n".join(lines)


def _format_annotations(node: ParseNode | LeafNode) -> str:
    parts = []
    if node.inferred_type is not None:
        parts.append(f"[type={node.inferred_type}]")
    if node.symbol_ref is not None:
        parts.append(f"[ref={node.symbol_ref}]")
    if not parts:
        return ""
    return " " + " ".join(parts)


def format_annotated_tree(root: ParseNode | LeafNode, indent: int = 0) -> str:
    pad = "  " * indent
    suffix = _format_annotations(root)
    if isinstance(root, LeafNode):
        tok = root.token
        return f'{pad}{tok.type.name} "{tok.lexeme}" ({tok.line}:{tok.column}){suffix}'

    lines = [f"{pad}{root.rule}{suffix}"]
    for child in root.children:
        lines.append(format_annotated_tree(child, indent + 1))
    return "\n".join(lines)


def format_semantic_output(result: SemanticResult) -> str:
    if result.lex_errors or result.parse_errors or result.semantic_errors:
        lines = [err.message for err in result.lex_errors]
        lines.extend(err.message for err in result.parse_errors)
        lines.extend(err.message for err in result.semantic_errors)
        return "\n".join(lines) + "\n"

    return (
        "Semantic Analysis Successful. Program is valid.\n\n"
        + format_scoped_symbol_table(result.symbol_table)
        + "\n\nAnnotated Parse Tree\n"
        + format_annotated_tree(result.tree)
        + "\n"
    )
