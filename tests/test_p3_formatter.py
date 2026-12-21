import io
import os
import sys
import tempfile
from contextlib import redirect_stdout

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.errors import LexicalError, ParseError, SemanticError
from src.main import main
from src.parse_tree import LeafNode, ParseNode
from src.scoped_symbol_table import ScopedSymbolTable, SemanticSymbol
from src.semantic_analyzer import SemanticResult, analyze
from src.semantic_formatter import (
    format_annotated_tree,
    format_scoped_symbol_table,
    format_semantic_output,
)
from src.token import Token
from src.token_type import TokenType


def test_format_scoped_symbol_table_all_archived_scopes():
    table = ScopedSymbolTable()
    table.define(SemanticSymbol("Student", "class", "Student", "global", 1, 7))

    table.enter_scope("class:Student", "class")
    table.define(SemanticSymbol("age", "field", "int", "class:Student", 2, 9))
    table.define(
        SemanticSymbol(
            "add",
            "method",
            "int",
            "class:Student",
            3,
            16,
            param_types=["int", "float"],
            return_type="int",
        )
    )

    table.enter_scope("method:Student.add", "method")
    table.define(SemanticSymbol("a", "parameter", "int", "method:Student.add", 3, 24))
    table.define(SemanticSymbol("b", "parameter", "float", "method:Student.add", 3, 33))

    # Popped block scope must still appear in the dump
    table.enter_scope("block#1", "block")
    table.define(SemanticSymbol("temp", "variable", "int", "block#1", 4, 13))
    table.exit_scope()

    # Empty block scope should show "(empty)"
    table.enter_scope("block#2", "block")
    table.exit_scope()

    table.exit_scope()
    table.exit_scope()

    dump = format_scoped_symbol_table(table)
    assert dump.startswith("Symbol Table\n")
    assert "Scope: global (global)" in dump
    assert "Name: Student, Kind: class, Type: Student, Scope: global, Location: 1:7" in dump
    assert "Scope: class:Student (class, parent: global)" in dump
    assert "Name: age, Kind: field, Type: int, Scope: class:Student, Location: 2:9" in dump
    assert (
        "Name: add, Kind: method, Type: int, Params: (int, float), Returns: int, "
        "Scope: class:Student, Location: 3:16" in dump
    )
    assert "Scope: method:Student.add (method, parent: class:Student)" in dump
    assert "Name: a, Kind: parameter, Type: int, Scope: method:Student.add, Location: 3:24" in dump
    assert "Scope: block#1 (block, parent: method:Student.add)" in dump
    assert "Name: temp, Kind: variable, Type: int, Scope: block#1, Location: 4:13" in dump
    assert "Scope: block#2 (block, parent: method:Student.add)\n  (empty)" in dump


def test_format_annotated_tree():
    root = ParseNode("Expression", inferred_type="int")
    ident = LeafNode(
        Token(TokenType.IDENTIFIER, "age", 3, 13),
        inferred_type="int",
        symbol_ref="method:Student.main:age@2:13",
    )
    plus = LeafNode(Token(TokenType.MATHOP, "+", 3, 17))
    num = LeafNode(Token(TokenType.NUMBER, "1", 3, 19), inferred_type="int")
    ref_only = ParseNode("CallSuffix", symbol_ref="class:Student:helper@1:1")

    root.add(ident)
    root.add(plus)
    root.add(num)
    root.add(ref_only)

    text = format_annotated_tree(root)
    lines = text.splitlines()
    assert lines[0] == "Expression [type=int]"
    assert lines[1] == '  IDENTIFIER "age" (3:13) [type=int] [ref=method:Student.main:age@2:13]'
    assert lines[2] == '  MATHOP "+" (3:17)'
    assert lines[3] == '  NUMBER "1" (3:19) [type=int]'
    assert lines[4] == "  CallSuffix [ref=class:Student:helper@1:1]"


def test_format_semantic_output_success():
    src = """class Student {
    int age;
    public static void main(String[] args) {
    }
}
"""
    result = analyze(src)
    assert not result.lex_errors
    assert not result.parse_errors
    assert not result.semantic_errors

    out = format_semantic_output(result)
    assert out.startswith("Semantic Analysis Successful. Program is valid.\n\nSymbol Table\n")
    assert "Name: Student, Kind: class, Type: Student" in out
    assert "Name: age, Kind: field, Type: int" in out
    assert "Name: main, Kind: method, Type: void, Params: (String[]), Returns: void" in out
    assert "Name: args, Kind: parameter, Type: String[]" in out
    assert "\n\nAnnotated Parse Tree\nProgram\n" in out
    assert 'IDENTIFIER "Student" (1:7) [type=Student] [ref=global:Student@1:7]' in out
    assert 'IDENTIFIER "age" (2:9) [type=int] [ref=class:Student:age@2:9]' in out


def test_format_semantic_output_errors_and_order():
    # Real semantic error (missing main)
    res_missing_main = analyze("class NoMain {\n    int x;\n}\n")
    out_missing = format_semantic_output(res_missing_main)
    assert "Semantic Analysis Successful." not in out_missing
    assert "Semantic Error: Program must contain a 'public static void main' method" in out_missing

    # Mixed lex + parse + semantic errors must appear in phase order
    mixed = SemanticResult(
        tree=ParseNode("Program"),
        symbol_table=ScopedSymbolTable(),
        lex_errors=[LexicalError("Error: invalid character '@' at line 1, column 1.", 1, 1)],
        parse_errors=[ParseError("Syntax Error: Expected ';' at line 2, column 5, but found '}'.", 2, 5)],
        semantic_errors=[SemanticError("Semantic Error: Undeclared variable 'x' at line 3, column 9.", 3, 9)],
    )
    out_mixed = format_semantic_output(mixed)
    assert "Semantic Analysis Successful." not in out_mixed
    lex_pos = out_mixed.index("invalid character '@'")
    parse_pos = out_mixed.index("Syntax Error:")
    sem_pos = out_mixed.index("Semantic Error:")
    assert lex_pos < parse_pos < sem_pos


def test_cli_phase_semantic():
    valid_src = """class Main {
    public static void main() {
    }
}
"""
    invalid_src = """class Main {
    int x;
}
"""
    with tempfile.NamedTemporaryFile("w", suffix=".java", delete=False, encoding="utf-8") as tmp:
        tmp.write(valid_src)
        valid_path = tmp.name
    with tempfile.NamedTemporaryFile("w", suffix=".java", delete=False, encoding="utf-8") as tmp:
        tmp.write(invalid_src)
        invalid_path = tmp.name
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tmp:
        out_path = tmp.name

    try:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["--phase", "semantic", valid_path])
        assert code == 0
        assert buf.getvalue().startswith("Semantic Analysis Successful. Program is valid.\n\nSymbol Table\n")
        assert "\n\nAnnotated Parse Tree\nProgram\n" in buf.getvalue()

        # Write to file with -o
        buf_file = io.StringIO()
        with redirect_stdout(buf_file):
            code = main(["--phase", "semantic", valid_path, "-o", out_path])
        assert code == 0
        assert buf_file.getvalue() == ""
        with open(out_path, encoding="utf-8") as f:
            assert f.read().startswith("Semantic Analysis Successful. Program is valid.\n")

        # Without --strict, semantic errors exit 0; with --strict, exit 1
        buf_err = io.StringIO()
        with redirect_stdout(buf_err):
            code = main(["--phase", "semantic", invalid_path])
        assert code == 0
        assert "Semantic Error:" in buf_err.getvalue()

        buf_strict = io.StringIO()
        with redirect_stdout(buf_strict):
            code = main(["--phase", "semantic", "--strict", invalid_path])
        assert code == 1
        assert "Semantic Error:" in buf_strict.getvalue()

        buf_strict_ok = io.StringIO()
        with redirect_stdout(buf_strict_ok):
            code = main(["--phase", "semantic", "--strict", valid_path])
        assert code == 0
    finally:
        os.remove(valid_path)
        os.remove(invalid_path)
        os.remove(out_path)


if __name__ == "__main__":
    test_format_scoped_symbol_table_all_archived_scopes()
    test_format_annotated_tree()
    test_format_semantic_output_success()
    test_format_semantic_output_errors_and_order()
    test_cli_phase_semantic()
    print("All P3-4 semantic formatter and CLI tests passed!")
