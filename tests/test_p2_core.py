import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.errors import LexicalError, ParseError, SemanticError
from src.lexer import tokenize
from src.parse_tree import LeafNode, ParseNode
from src.parser import Parser, parse
from src.token import Token
from src.token_type import TokenType


def test_parse_tree_and_errors_contracts():
    tok = Token(TokenType.INT, "int", 1, 1)
    leaf = LeafNode(tok)
    assert leaf.token == tok
    assert leaf.inferred_type is None
    assert leaf.symbol_ref is None

    root = ParseNode("Program")
    empty_child = ParseNode("Modifiers")
    root.add(empty_child)
    assert root.first_token() is None

    root.add(leaf)
    assert root.first_token() == tok

    perr = ParseError("Syntax Error: Expected ';' at line 1, column 5, but found '}'.", 1, 5)
    serr = SemanticError("Semantic Error: Undeclared variable 'x' at line 2, column 3.", 2, 3)
    assert perr.line == 1 and perr.column == 5
    assert serr.line == 2 and serr.column == 3


def test_parser_helpers():
    tokens, _, _ = tokenize("int x = 5;")
    p = Parser(tokens)
    assert p.peek().type is TokenType.INT
    assert p.peek_next().type is TokenType.IDENTIFIER
    assert p.is_base_type()
    assert not p.is_at_end()

    assert p.match(TokenType.FLOAT) is None
    matched = p.match(TokenType.INT)
    assert matched is not None and matched.lexeme == "int"
    assert p.peek().type is TokenType.IDENTIFIER

    ident = p.expect(TokenType.IDENTIFIER, "identifier")
    assert isinstance(ident, LeafNode) and ident.token.lexeme == "x"
    assert len(p.errors) == 0

    missing = p.expect(TokenType.SEMICOLON, ";")
    assert missing is None
    assert len(p.errors) == 1
    assert "Expected ';'" in p.errors[0].message


def test_valid_class_fields_and_methods():
    src = """
    class Student {
        public static int count = 0;
        boolean active = true;
        int[] scores;

        public static void main(String[] args) {
        }

        float average(int a, float b) {
        }
    }
    """
    tree, lex_errors, parse_errors = parse(src)
    assert lex_errors == []
    assert parse_errors == []
    assert tree.rule == "Program"

    class_nodes = [c for c in tree.children if isinstance(c, ParseNode) and c.rule == "ClassDecl"]
    assert len(class_nodes) == 1

    member_list = [c for c in class_nodes[0].children if isinstance(c, ParseNode) and c.rule == "MemberList"][0]
    members = member_list.children
    assert len(members) == 5
    assert members[0].children[0].rule == "FieldDecl"
    assert members[1].children[0].rule == "FieldDecl"
    assert members[2].children[0].rule == "FieldDecl"
    assert members[3].children[0].rule == "MethodDecl"
    assert members[4].children[0].rule == "MethodDecl"


def test_multiple_classes_and_main_without_args():
    src = """
    class Helper {
        int id;
    }
    class Main {
        public static void main() {
        }
    }
    """
    tree, lex_errors, parse_errors = parse(src)
    assert lex_errors == []
    assert parse_errors == []
    class_nodes = [c for c in tree.children if isinstance(c, ParseNode) and c.rule == "ClassDecl"]
    assert len(class_nodes) == 2


def test_syntax_errors_and_recovery():
    src = """
    class Broken {
        int x = 10
        int y = 20;
        ???
        void ok() {
        }
    }
    """
    tree, lex_errors, parse_errors = parse(src)
    assert tree.rule == "Program"
    # Lexical errors from '???' are collected, and missing ';' is reported
    assert len(lex_errors) == 3
    assert len(parse_errors) >= 1
    assert "Expected ';'" in parse_errors[0].message


def test_empty_source_reports_error():
    tree, lex_errors, parse_errors = parse("")
    assert lex_errors == []
    assert len(parse_errors) == 1
    assert "Expected 'class'" in parse_errors[0].message
    assert "found 'EOF'" in parse_errors[0].message


def test_recovery_never_gets_stuck():
    # Each of these used to loop forever on the bad token
    cases = [
        ("class A { } }", "found '}'"),
        ("int x; class A { }", "Expected 'class'"),
        ("class A { if (x) { } }", "Expected 'member declaration'"),
        ("class A { void f(int a int b) { } }", "Expected ')'"),
        ("class A { void f(x y) { } }", "Expected ')'"),
    ]
    for src, expected in cases:
        tree, lex_errors, parse_errors = parse(src)
        assert lex_errors == []
        assert expected in parse_errors[0].message

    # Parsing continues with the next class after an extra '}'
    tree, _, parse_errors = parse("class A { } } class B { }")
    assert len(parse_errors) == 1
    assert [c.rule for c in tree.children if isinstance(c, ParseNode)] == ["ClassDecl", "ClassDecl"]


if __name__ == "__main__":
    test_parse_tree_and_errors_contracts()
    test_parser_helpers()
    test_valid_class_fields_and_methods()
    test_multiple_classes_and_main_without_args()
    test_syntax_errors_and_recovery()
    test_empty_source_reports_error()
    test_recovery_never_gets_stuck()
    print("All P2-1 core parser tests passed!")
