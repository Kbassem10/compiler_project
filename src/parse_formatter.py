from .errors import LexicalError, ParseError
from .parse_tree import LeafNode, ParseNode


def format_parse_tree(root: ParseNode | LeafNode, indent: int = 0) -> str:
    pad = "  " * indent
    if isinstance(root, LeafNode):
        tok = root.token
        return f'{pad}{tok.type.name} "{tok.lexeme}" ({tok.line}:{tok.column})'

    lines = [f"{pad}{root.rule}"]
    for child in root.children:
        lines.append(format_parse_tree(child, indent + 1))
    return "\n".join(lines)


def format_parse_output(
    tree: ParseNode,
    lex_errors: list[LexicalError],
    parse_errors: list[ParseError],
) -> str:
    if lex_errors or parse_errors:
        lines = [err.message for err in lex_errors]
        lines.extend(err.message for err in parse_errors)
        return "\n".join(lines) + "\n"

    return "Syntax Analysis Successful.\n\n" + format_parse_tree(tree) + "\n"
