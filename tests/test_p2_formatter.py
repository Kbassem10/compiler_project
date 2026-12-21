import io
import os
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout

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


def test_eof_error_message():
    src = "class A {\n    public static void main() {\n    }\n"
    tree, lex_errs, parse_errs = parse(src)
    eof_errors = [err.message for err in parse_errs if "but found 'EOF'." in err.message]
    assert eof_errors

    out = format_parse_output(tree, lex_errs, parse_errs)
    assert eof_errors[0] in out
    assert "Syntax Analysis Successful." not in out


def test_cli_output_file():
    src = "class Main {\n    public static void main() {\n        int a = 1;\n    }\n}\n"
    with tempfile.NamedTemporaryFile("w", suffix=".java", delete=False, encoding="utf-8") as tmp:
        tmp.write(src)
        src_path = tmp.name
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tmp:
        out_path = tmp.name

    try:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["--phase", "parse", src_path, "-o", out_path])
        assert code == 0
        assert buf.getvalue() == ""
        with open(out_path, encoding="utf-8") as out_file:
            assert out_file.read().startswith("Syntax Analysis Successful.\n\nProgram\n")
    finally:
        os.remove(src_path)
        os.remove(out_path)


def test_cli_strict_exit_code():
    invalid_src = "class Main {\n    public static void main() {\n        int a = 1\n    }\n}\n"
    valid_src = "class Main {\n    public static void main() {\n        int a = 1;\n    }\n}\n"
    paths = []
    for src in (invalid_src, valid_src):
        with tempfile.NamedTemporaryFile("w", suffix=".java", delete=False, encoding="utf-8") as tmp:
            tmp.write(src)
            paths.append(tmp.name)

    try:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["--phase", "parse", paths[0]])
        assert code == 0

        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["--phase", "parse", "--strict", paths[0]])
        assert code == 1

        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["--phase", "parse", "--strict", paths[1]])
        assert code == 0
    finally:
        for path in paths:
            os.remove(path)


def test_cli_output_write_error():
    src = "class Main {\n    public static void main() {\n    }\n}\n"
    with tempfile.NamedTemporaryFile("w", suffix=".java", delete=False, encoding="utf-8") as tmp:
        tmp.write(src)
        src_path = tmp.name
    out_dir = tempfile.mkdtemp()

    try:
        # A directory cannot be opened as an output file
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            code = main(["--phase", "parse", src_path, "-o", out_dir])
        assert code == 1
        assert err.getvalue().startswith(f"Error: cannot write '{out_dir}'")
    finally:
        os.remove(src_path)
        os.rmdir(out_dir)


def test_cli_non_utf8_file():
    with tempfile.NamedTemporaryFile("wb", suffix=".java", delete=False) as tmp:
        tmp.write(b"class A { \xff\xfe }")
        path = tmp.name

    try:
        out = io.StringIO()
        err = io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["--phase", "parse", path])
        assert code == 1
        assert out.getvalue() == ""
        assert err.getvalue() == f"Error: '{path}' is not a UTF-8 text file.\n"
    finally:
        os.remove(path)


if __name__ == "__main__":
    test_format_parse_tree_and_success_output()
    test_format_parse_output_errors_order()
    test_cli_phase_lex_and_parse()
    test_eof_error_message()
    test_cli_output_file()
    test_cli_strict_exit_code()
    test_cli_output_write_error()
    test_cli_non_utf8_file()
    print("All P2-4 formatter and CLI tests passed!")
