import io
import os
import sys
import tempfile
from contextlib import redirect_stdout

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.main import main
from src.parse_formatter import format_parse_output, format_parse_tree
from src.parser import parse


def test_format_parse_tree_and_success_output():
    src = """class Student {
    public static void main() {
        int x = 10;
    }
}
"""
    tree, lex_errs, parse_errs = parse(src)
    assert not lex_errs and not parse_errs

    tree_text = format_parse_tree(tree)
    assert tree_text.startswith("Program\n  ClassDecl\n")
    assert 'CLASS "class" (1:1)' in tree_text
    assert 'IDENTIFIER "Student" (1:7)' in tree_text

    out = format_parse_output(tree, lex_errs, parse_errs)
    assert out.startswith("Syntax Analysis Successful.\n\nProgram\n")


def test_format_parse_output_errors_order():
    src = """class Broken {
    int x = 10
    ???
}
"""
    tree, lex_errs, parse_errs = parse(src)
    out = format_parse_output(tree, lex_errs, parse_errs)
    assert "Syntax Analysis Successful." not in out
    assert lex_errs and parse_errs
    first_lex_pos = out.index(lex_errs[0].message)
    first_parse_pos = out.index(parse_errs[0].message)
    assert first_lex_pos < first_parse_pos


def test_cli_phase_lex_and_parse():
    src = "class Main {\n    public static void main() {\n        int a = 1;\n    }\n}\n"
    with tempfile.NamedTemporaryFile("w", suffix=".java", delete=False, encoding="utf-8") as tmp:
        tmp.write(src)
        tmp_path = tmp.name

    try:
        buf_lex = io.StringIO()
        with redirect_stdout(buf_lex):
            code = main([tmp_path])
        assert code == 0
        assert "Lexeme: class, Token: CLASS" in buf_lex.getvalue()

        buf_parse = io.StringIO()
        with redirect_stdout(buf_parse):
            code = main(["--phase", "parse", tmp_path])
        assert code == 0
        assert buf_parse.getvalue().startswith("Syntax Analysis Successful.\n\nProgram\n")
    finally:
        os.remove(tmp_path)


if __name__ == "__main__":
    test_format_parse_tree_and_success_output()
    test_format_parse_output_errors_order()
    test_cli_phase_lex_and_parse()
    print("All P2-4 formatter and CLI tests passed!")
