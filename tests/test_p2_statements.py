import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.parse_tree import LeafNode, ParseNode
from src.parser import parse


def collect_rules(node: ParseNode | LeafNode) -> list[str]:
    if isinstance(node, LeafNode):
        return []
    result = [node.rule]
    for child in node.children:
        result.extend(collect_rules(child))
    return result


def find_nodes(node: ParseNode | LeafNode, rule: str) -> list[ParseNode]:
    if isinstance(node, LeafNode):
        return []
    found = [node] if node.rule == rule else []
    for child in node.children:
        found.extend(find_nodes(child, rule))
    return found


def test_var_decl_and_assign():
    src = """
    class Main {
        public static void main() {
            int x = 10;
            boolean flag = true;
            String name;
            name = "Ali";
            arr[0] = 5;
        }
    }
    """
    tree, lex_errs, parse_errs = parse(src)
    assert not lex_errs and not parse_errs, f"Unexpected errors: {lex_errs} {parse_errs}"
    rules = collect_rules(tree)
    assert rules.count("VarDecl") == 3
    assert rules.count("AssignStmt") == 2


def test_expr_and_return_stmts():
    src = """
    class Test {
        int getVal() {
            x;
            return 1;
        }
        void doNothing() {
            return;
        }
    }
    """
    tree, lex_errs, parse_errs = parse(src)
    assert not lex_errs and not parse_errs
    rules = collect_rules(tree)
    assert "ExprStmt" in rules
    assert rules.count("ReturnStmt") == 2


def test_if_dangling_else():
    src = """
    class Test {
        void check() {
            if (a)
                if (b)
                    x = 1;
                else
                    x = 2;
        }
    }
    """
    tree, lex_errs, parse_errs = parse(src)
    assert not lex_errs and not parse_errs
    if_nodes = find_nodes(tree, "IfStmt")
    assert len(if_nodes) == 2
    outer_if, inner_if = if_nodes[0], if_nodes[1]
    # Outer IfStmt must NOT have an ELSE child; inner IfStmt MUST have ELSE
    outer_tokens = [c.token.lexeme for c in outer_if.children if isinstance(c, LeafNode)]
    inner_tokens = [c.token.lexeme for c in inner_if.children if isinstance(c, LeafNode)]
    assert "else" not in outer_tokens
    assert "else" in inner_tokens


def test_while_and_for_loops():
    src = """
    class Loops {
        void run() {
            while (x) {
                x = 0;
            }
            for (int i = 0; i; i = 1) {
                y = 2;
            }
            for (; ; ) {
                return;
            }
        }
    }
    """
    tree, lex_errs, parse_errs = parse(src)
    assert not lex_errs and not parse_errs
    rules = collect_rules(tree)
    assert "WhileStmt" in rules
    assert rules.count("ForStmt") == 2
    assert rules.count("ForInit") == 2
    assert rules.count("ForUpdate") == 2


def test_panic_mode_recovery():
    src = """
    class Broken {
        public static void main() {
            int age = 20
            int valid = 5;
            if () {
                valid = 10;
            }
            int after = 99;
        }
    }
    """
    _, lex_errs, parse_errs = parse(src)
    assert not lex_errs
    # Should catch both the missing ';' and the missing condition in if(), and still parse 'after'
    assert len(parse_errs) >= 2
    assert parse_errs[0].message.startswith("Syntax Error: Expected ';'")


def test_invalid_assignment_target():
    src = """
    class A {
        public static void main() {
            5 = x;
            go() = 1;
            for (1 = i; i < 3; i = i + 1) { }
            x = 2;
        }
    }
    """
    _, lex_errs, parse_errs = parse(src)
    assert not lex_errs
    # One clear error per bad target, nothing extra, and x = 2 still parses
    assert len(parse_errs) == 3
    for err in parse_errs:
        assert err.message.startswith("Syntax Error: Expected 'assignment target'")
    assert "found '5'" in parse_errs[0].message
    assert "found 'go'" in parse_errs[1].message


if __name__ == "__main__":
    test_var_decl_and_assign()
    test_expr_and_return_stmts()
    test_if_dangling_else()
    test_while_and_for_loops()
    test_panic_mode_recovery()
    test_invalid_assignment_target()
    print("All P2-2 statement parser tests passed!")