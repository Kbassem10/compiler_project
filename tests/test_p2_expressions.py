import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.lexer import tokenize
from src.parse_tree import LeafNode, ParseNode
from src.parser import Parser, parse
from src.parser_expressions import parse_expression


def _parse_expr_str(expr_src: str) -> tuple[ParseNode, list]:
    tokens, lex_errs, _ = tokenize(expr_src)
    assert not lex_errs, f"Unexpected lex errors: {lex_errs}"
    parser = Parser(tokens)
    node = parse_expression(parser)
    return node, parser.errors


def _leaves(node: ParseNode | LeafNode) -> list[str]:
    if isinstance(node, LeafNode):
        return [node.token.lexeme]
    out = []
    for child in node.children:
        out.extend(_leaves(child))
    return out


def _find_nodes(node: ParseNode | LeafNode, rule: str) -> list[ParseNode]:
    if isinstance(node, LeafNode):
        return []
    found = [node] if node.rule == rule else []
    for child in node.children:
        found.extend(_find_nodes(child, rule))
    return found


def test_primary_literals_and_parentheses():
    for src in ("42", "3.14", '"hello"', "'a'", "true", "false", "count", "(x)"):
        node, errs = _parse_expr_str(src)
        assert not errs, f"Failed on {src}: {errs}"
        assert node.rule == "Expression"

    # "boolean" shares TokenType.BOOLEAN with true/false, but is NOT a literal
    _, errs = _parse_expr_str("boolean")
    assert len(errs) == 1
    assert "Expected 'expression'" in errs[0].message


def test_operator_precedence_and_unary():
    # 1 + 2 * 3 -> Additive has [Mult(1), '+', Mult(2 * 3)]
    node, errs = _parse_expr_str("1 + 2 * 3")
    assert not errs
    comp = node.children[0]
    add = comp.children[0]
    assert add.rule == "Additive"
    assert len(add.children) == 3
    assert add.children[1].token.lexeme == "+"
    right_mult = add.children[2]
    assert right_mult.rule == "Multiplicative"
    assert _leaves(right_mult) == ["2", "*", "3"]

    # Comparison is lowest precedence: 1 + 2 == 3 * 4
    node2, errs2 = _parse_expr_str("1 + 2 == 3 * 4")
    assert not errs2
    comp2 = node2.children[0]
    assert comp2.rule == "Comparison"
    assert len(comp2.children) == 3
    assert comp2.children[1].token.lexeme == "=="
    assert _leaves(comp2.children[0]) == ["1", "+", "2"]
    assert _leaves(comp2.children[2]) == ["3", "*", "4"]

    # Unary is right-associative and binds looser than postfix: --arr[0]
    node3, errs3 = _parse_expr_str("--arr[0]")
    assert not errs3
    u1 = node3.children[0].children[0].children[0].children[0]
    assert u1.rule == "Unary" and u1.children[0].token.lexeme == "-"
    u2 = u1.children[1]
    assert u2.rule == "Unary" and u2.children[0].token.lexeme == "-"
    u3 = u2.children[1]
    assert u3.rule == "Unary" and u3.children[0].rule == "Postfix"
    assert _leaves(u3.children[0]) == ["arr", "[", "0", "]"]


def test_postfix_calls_indexing_and_members():
    # Method call with 0 args and multiple args
    n0, e0 = _parse_expr_str("ping()")
    assert not e0
    assert _find_nodes(n0, "ArgList")[0].children == []

    n1, e1 = _parse_expr_str("calc(a, b + 1, true)")
    assert not e1
    arg_list = _find_nodes(n1, "ArgList")[0]
    expr_args = [c for c in arg_list.children if isinstance(c, ParseNode)]
    assert len(expr_args) == 3

    # Chained postfix: obj.items(1, 2)[0].value
    n2, e2 = _parse_expr_str("obj.items(1, 2)[0].value")
    assert not e2
    postfix = _find_nodes(n2, "Postfix")[0]
    assert [c.rule for c in postfix.children] == [
        "Primary",
        "MemberSuffix",
        "IndexSuffix",
        "MemberSuffix",
    ]
    assert _leaves(postfix) == ["obj", ".", "items", "(", "1", ",", "2", ")", "[", "0", "]", ".", "value"]


def test_full_program_expressions_integration():
    src = """
    class Calculator {
        int base = 10 + 2 * 5;

        int compute(int a, int[] arr) {
            int res = -a + arr[0];
            if (res >= base == false) {
                res = helper(res, (a + 1) * 2);
            }
            for (int i = 0; i < 3; i = i + 1) {
                res = res + obj.step(i);
            }
            return res;
        }
    }
    """
    tree, lex_errs, parse_errs = parse(src)
    assert not lex_errs and not parse_errs, f"Unexpected errors: {lex_errs} {parse_errs}"
    assert tree.rule == "Program"
    assert len(_find_nodes(tree, "CallSuffix")) == 1
    assert len(_find_nodes(tree, "MemberSuffix")) == 1
    assert len(_find_nodes(tree, "IndexSuffix")) == 1


def test_malformed_expressions_and_recovery():
    src = """
    class Broken {
        public static void main() {
            int a = ();
            int b = arr[];
            int c = foo(1, );
            int d = (1 + 2;
            int e = obj.;
            int ok = 5 + 6;
        }
    }
    """
    _, lex_errs, parse_errs = parse(src)
    assert not lex_errs
    messages = [e.message for e in parse_errs]
    assert len(parse_errs) == 5, f"Expected 5 errors, got {len(parse_errs)}: {messages}"
    assert "Expected 'expression'" in messages[0]
    assert "Expected 'expression'" in messages[1]
    assert "Expected 'expression'" in messages[2]
    assert "Expected ')'" in messages[3]
    assert "Expected 'identifier'" in messages[4]


if __name__ == "__main__":
    test_primary_literals_and_parentheses()
    test_operator_precedence_and_unary()
    test_postfix_calls_indexing_and_members()
    test_full_program_expressions_integration()
    test_malformed_expressions_and_recovery()
    print("All P2-3 expression parser tests passed!")
