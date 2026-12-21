import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.parse_tree import LeafNode, ParseNode
from src.parser import parse
from src.scoped_symbol_table import ERROR_TYPE
from src.semantic_analyzer import SemanticAnalyzer, analyze, find_child, find_children
from src.semantic_types import check_expression


def _find_all(node: ParseNode, rule: str) -> list[ParseNode]:
    found: list[ParseNode] = []
    if node.rule == rule:
        found.append(node)
    for child in node.children:
        if isinstance(child, ParseNode):
            found.extend(_find_all(child, rule))
    return found


def _find_all_leaves(node: ParseNode) -> list[LeafNode]:
    leaves: list[LeafNode] = []
    for child in node.children:
        if isinstance(child, LeafNode):
            leaves.append(child)
        else:
            leaves.extend(_find_all_leaves(child))
    return leaves


def _eval_expr_in_program(extra_members: str, expr: str) -> tuple[str, list[str], ParseNode]:
    full_src = f"""
    class Helper {{
        int hField = 5;
        int add(int a, int b) {{ return a; }}
        float add(float a, float b) {{ return a; }}
    }}
    class Test {{
        {extra_members}
        void _holder() {{
            {expr};
        }}
        public static void main() {{
        }}
    }}
    """
    tree, lex_errs, parse_errs = parse(full_src)
    assert lex_errs == [], f"Unexpected lex errors: {lex_errs}"
    assert parse_errs == [], f"Unexpected parse errors: {parse_errs}"

    analyzer = SemanticAnalyzer(tree)
    analyzer._pass1_register_declarations()
    test_cls = [c for c in find_children(tree, "ClassDecl") if c.children[1].token.lexeme == "Test"][0]
    analyzer.current_class = "Test"
    analyzer.table.current = analyzer._class_scopes[id(test_cls)]

    expr_stmt = _find_all(test_cls, "ExprStmt")[0]
    target_expr = find_child(expr_stmt, "Expression")
    assert target_expr is not None
    inferred = check_expression(analyzer, target_expr)
    return inferred, [e.message for e in analyzer.errors], target_expr


def test_literals_and_char_validation():
    t_int, errs, _ = _eval_expr_in_program("", "42")
    assert t_int == "int" and errs == []

    t_float, errs, _ = _eval_expr_in_program("", "3.14")
    assert t_float == "float" and errs == []

    t_bool, errs, _ = _eval_expr_in_program("", "true")
    assert t_bool == "boolean" and errs == []

    t_str, errs, _ = _eval_expr_in_program("", '"hello"')
    assert t_str == "String" and errs == []

    t_char, errs, _ = _eval_expr_in_program("", "'a'")
    assert t_char == "char" and errs == []

    t_esc, errs, _ = _eval_expr_in_program("", r"'\n'")
    assert t_esc == "char" and errs == []

    t_empty_char, errs, _ = _eval_expr_in_program("", "''")
    assert t_empty_char == ERROR_TYPE
    assert any("Invalid character literal" in m for m in errs)

    t_multi_char, errs, _ = _eval_expr_in_program("", "'ab'")
    assert t_multi_char == ERROR_TYPE
    assert any("Invalid character literal" in m for m in errs)


def test_mathop_and_string_concat():
    t, errs, _ = _eval_expr_in_program("", "1 + 2 * 3")
    assert t == "int" and errs == []

    t, errs, _ = _eval_expr_in_program("", "1 + 2.5")
    assert t == "float" and errs == []

    # '+' String concatenation with String, int, float, boolean, char
    for expr in ['"a" + "b"', '"x=" + 1', '1 + "x"', '"f=" + 2.5', '"b=" + true', "\"c=\" + 'z'"]:
        t, errs, _ = _eval_expr_in_program("", expr)
        assert t == "String" and errs == [], f"Failed for {expr}: {t}, {errs}"

    # Non-'+' math ops on String or boolean fail
    t, errs, _ = _eval_expr_in_program("", '"a" - "b"')
    assert t == ERROR_TYPE and any("Operator '-'" in m for m in errs)

    t, errs, _ = _eval_expr_in_program("", "true + 1")
    assert t == ERROR_TYPE and any("Operator '+'" in m for m in errs)

    # '+' with array + String is rejected (arrays are not in CONCAT_TYPES)
    t, errs, _ = _eval_expr_in_program("int[] arr;", '"arr=" + arr')
    assert t == ERROR_TYPE and any("Operator '+'" in m for m in errs)


def test_unary_and_logop():
    t, errs, _ = _eval_expr_in_program("", "-5")
    assert t == "int" and errs == []

    t, errs, _ = _eval_expr_in_program("", "+3.5")
    assert t == "float" and errs == []

    t, errs, _ = _eval_expr_in_program("", "-true")
    assert t == ERROR_TYPE and any("Unary operator '-'" in m for m in errs)

    t, errs, _ = _eval_expr_in_program("", "1 < 2.5")
    assert t == "boolean" and errs == []

    t, errs, _ = _eval_expr_in_program("", '"a" == "b"')
    assert t == "boolean" and errs == []

    t, errs, _ = _eval_expr_in_program("", "true != false")
    assert t == "boolean" and errs == []

    t, errs, _ = _eval_expr_in_program("", '"a" < "b"')
    assert t == ERROR_TYPE and any("requires numeric operands" in m for m in errs)

    t, errs, _ = _eval_expr_in_program("", '1 == "1"')
    assert t == ERROR_TYPE and any("cannot compare" in m for m in errs)


def test_array_indexing_and_length():
    t, errs, _ = _eval_expr_in_program("int[] nums; int i;", "nums[i]")
    assert t == "int" and errs == []

    t, errs, _ = _eval_expr_in_program("String[] names;", "names.length")
    assert t == "int" and errs == []

    t, errs, _ = _eval_expr_in_program("int[] nums;", "nums[1.5]")
    assert t == "int"  # base is still int[], only index error reported
    assert any("Array index must be int" in m for m in errs)

    t, errs, _ = _eval_expr_in_program("int x;", "x[0]")
    assert t == ERROR_TYPE and any("Cannot index non-array type" in m for m in errs)


def test_method_calls_and_overloading():
    members = """
        int calc(int x) { return x; }
        float calc(float x) { return x; }
        void noop() {}
    """
    t, errs, expr_node = _eval_expr_in_program(members, "calc(10)")
    assert t == "int" and errs == []
    # Verify symbol_ref was annotated on the called method identifier
    leaves = _find_all_leaves(expr_node)
    calc_leaf = [lf for lf in leaves if lf.token.lexeme == "calc"][0]
    assert calc_leaf.inferred_type == "int"
    assert calc_leaf.symbol_ref is not None and "calc@" in calc_leaf.symbol_ref

    # Cross-class static-style call and field access
    t, errs, _ = _eval_expr_in_program("", "Helper.add(1, 2)")
    assert t == "int" and errs == []

    t, errs, _ = _eval_expr_in_program("", "Helper.add(1, 2.5)")
    assert t == "float" and errs == []

    t, errs, _ = _eval_expr_in_program("", "Helper.hField")
    assert t == "int" and errs == []

    # Undeclared method
    t, errs, _ = _eval_expr_in_program("", "missing(1)")
    assert t == ERROR_TYPE and any("Undeclared method 'missing'" in m for m in errs)

    # Wrong arg count
    t, errs, _ = _eval_expr_in_program(members, "calc(1, 2)")
    assert t == ERROR_TYPE and any("expects 1 argument(s), but got 2" in m for m in errs)

    # Wrong arg type
    t, errs, _ = _eval_expr_in_program(members, 'calc("hi")')
    assert t == ERROR_TYPE and any("Argument 1 of method 'calc'" in m for m in errs)


def test_error_propagation_no_cascade_and_field_init_integration():
    # Undeclared variable inside a larger expression should produce only 1 error
    t, errs, _ = _eval_expr_in_program("", "(ghost + 1) * 2 < 10")
    assert t == ERROR_TYPE
    assert len(errs) == 1
    assert "Undeclared variable 'ghost'" in errs[0]

    # Full analyze() check on field initializers (int -> float widening OK, String -> int error)
    src = """
    class Demo {
        int a = 10;
        float b = a + 5;
        int bad = "oops";
        public static void main() {
        }
    }
    """
    res = analyze(src)
    assert res.lex_errors == []
    assert res.parse_errors == []
    assert len(res.semantic_errors) == 1
    assert "Variable 'bad' is declared as int, but a String value was provided." in res.semantic_errors[0].message

    # Verify annotation on `a` inside `float b = a + 5;`
    cls = find_child(res.tree, "ClassDecl")
    exprs = _find_all(cls, "Expression")
    # exprs[1] is `a + 5`
    assert exprs[1].inferred_type == "int"
    a_leaf = [lf for lf in _find_all_leaves(exprs[1]) if lf.token.lexeme == "a"][0]
    assert a_leaf.inferred_type == "int"
    assert a_leaf.symbol_ref is not None and "class:Demo:a@" in a_leaf.symbol_ref


if __name__ == "__main__":
    test_literals_and_char_validation()
    test_mathop_and_string_concat()
    test_unary_and_logop()
    test_array_indexing_and_length()
    test_method_calls_and_overloading()
    test_error_propagation_no_cascade_and_field_init_integration()
    print("All P3-2 expression type checker & annotator tests passed!")
