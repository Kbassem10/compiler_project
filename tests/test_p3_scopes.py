import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.scoped_symbol_table import (
    ERROR_TYPE,
    ScopedSymbolTable,
    SemanticSymbol,
    element_type,
    is_array_type,
    is_assignable,
    is_numeric,
)
from src.semantic_analyzer import analyze


def test_type_helpers_and_assignability():
    assert is_numeric("int")
    assert is_numeric("float")
    assert not is_numeric("boolean")
    assert not is_numeric("String")

    assert is_array_type("int[]")
    assert not is_array_type("int")
    assert element_type("String[]") == "String"
    assert element_type("char") is None

    assert is_assignable("int", "int")
    assert is_assignable("float", "int")  # implicit widening
    assert not is_assignable("int", "float")  # narrowing rejected
    assert not is_assignable("int", "String")
    assert is_assignable("int", ERROR_TYPE)
    assert is_assignable(ERROR_TYPE, "String")


def test_scope_archiving_and_shadowing_rules():
    table = ScopedSymbolTable()

    cls_sym = SemanticSymbol("Student", "class", "Student", "global", 1, 7)
    assert table.define(cls_sym) is None
    assert cls_sym.ref_id() == "global:Student@1:7"

    table.enter_scope("class:Student", "class")
    field_x = SemanticSymbol("x", "field", "int", "class:Student", 2, 9)
    assert table.define(field_x) is None
    # Duplicate field in same class is rejected
    dup_field = SemanticSymbol("x", "field", "float", "class:Student", 3, 11)
    assert table.define(dup_field) is field_x

    table.enter_scope("method:Student.main", "method")
    # Parameter may shadow a class field
    param_x = SemanticSymbol("x", "parameter", "float", "method:Student.main", 4, 20)
    assert table.define(param_x) is None
    assert table.lookup("x") is param_x

    # Local variable in nested block may NOT redeclare a parameter of the same method
    table.enter_scope("block#1", "block")
    local_x = SemanticSymbol("x", "variable", "int", "block#1", 5, 13)
    assert table.define(local_x) is param_x

    local_y = SemanticSymbol("y", "variable", "int", "block#1", 6, 13)
    assert table.define(local_y) is None
    assert table.lookup("y") is local_y
    table.exit_scope()

    # After exiting block#1, y is out of scope, so a sibling block may declare its own y
    assert table.lookup("y") is None
    table.enter_scope("block#2", "block")
    sibling_y = SemanticSymbol("y", "variable", "boolean", "block#2", 8, 17)
    assert table.define(sibling_y) is None
    assert table.lookup("y") is sibling_y
    table.exit_scope()

    table.exit_scope()  # exit method
    table.exit_scope()  # exit class
    assert table.current is table.global_scope

    # All 5 scopes must remain archived in all_scopes for the final dump
    scope_names = [s.name for s in table.all_scopes]
    assert scope_names == [
        "global",
        "class:Student",
        "method:Student.main",
        "block#1",
        "block#2",
    ]


def test_method_signatures_and_lookup():
    table = ScopedSymbolTable()
    table.enter_scope("class:MathUtil", "class")

    m1 = SemanticSymbol("add", "method", "int", "class:MathUtil", 2, 9, ["int", "int"], "int")
    m2 = SemanticSymbol("add", "method", "float", "class:MathUtil", 3, 11, ["float", "float"], "float")
    m1_dup = SemanticSymbol("add", "method", "int", "class:MathUtil", 4, 9, ["int", "int"], "int")

    assert table.define(m1) is None
    assert table.define(m2) is None  # overloaded signature is allowed
    assert table.define(m1_dup) is m1  # duplicate signature is rejected

    found = table.lookup_method(None, "add")
    assert len(found) == 2
    assert found[0] is m1 and found[1] is m2

    table.exit_scope()
    found_cross = table.lookup_method("MathUtil", "add")
    assert len(found_cross) == 2
    assert table.lookup_method("Missing", "add") == []

    cls_scope = table.get_class_scope("MathUtil")
    assert cls_scope is not None
    assert table.lookup_in_scope(cls_scope, "add") is m1


def test_valid_program_pass1_and_main_variants():
    src_args = """
    class Helper {
        int value;
        int compute(int a) {
            return a;
        }
        float compute(float a) {
            return a;
        }
    }
    class Main {
        public static void main(String[] args) {
        }
    }
    """
    res = analyze(src_args)
    assert res.lex_errors == []
    assert res.parse_errors == []
    assert res.semantic_errors == []

    scope_names = [s.name for s in res.symbol_table.all_scopes]
    assert "global" in scope_names
    assert "class:Helper" in scope_names
    assert "class:Main" in scope_names
    assert "method:Main.main" in scope_names
    assert len(res.symbol_table.lookup_method("Helper", "compute")) == 2

    src_no_args = """
    class App {
        public static void main() {
        }
    }
    """
    res2 = analyze(src_no_args)
    assert res2.semantic_errors == []


def test_duplicate_declarations_and_params():
    src = """
    class Dup {
        int x;
        float x;
        void f(int a, float a) {
        }
        int f(int z) {
            return z;
        }
        void f(int k) {
        }
        public static void main() {
        }
    }
    class Dup {
    }
    """
    res = analyze(src)
    assert res.lex_errors == []
    assert res.parse_errors == []
    msgs = [e.message for e in res.semantic_errors]
    assert any("Class 'Dup'" in m and "already declared" in m for m in msgs)
    assert any("Variable 'x'" in m and "already declared" in m for m in msgs)
    assert any("Method 'f'" in m and "already declared" in m for m in msgs)
    assert any("Parameter 'a'" in m and "already declared" in m for m in msgs)


def test_missing_or_invalid_main():
    no_main = """
    class OnlyHelper {
        int run() {
            return 1;
        }
    }
    """
    res1 = analyze(no_main)
    assert len(res1.semantic_errors) == 1
    assert "public static void main" in res1.semantic_errors[0].message

    bad_main = """
    class BadMain {
        public void main(String[] args) {
        }
    }
    """
    res2 = analyze(bad_main)
    assert len(res2.semantic_errors) == 1
    assert "public static void main" in res2.semantic_errors[0].message

    bad_param_main = """
    class BadParamMain {
        public static void main(int x) {
        }
    }
    """
    res3 = analyze(bad_param_main)
    assert len(res3.semantic_errors) == 1
    assert "public static void main" in res3.semantic_errors[0].message


def test_skips_semantic_analysis_on_syntax_error():
    broken = "class Broken { int x = 5 }"
    res = analyze(broken)
    assert len(res.parse_errors) >= 1
    assert res.semantic_errors == []


if __name__ == "__main__":
    test_type_helpers_and_assignability()
    test_scope_archiving_and_shadowing_rules()
    test_method_signatures_and_lookup()
    test_valid_program_pass1_and_main_variants()
    test_duplicate_declarations_and_params()
    test_missing_or_invalid_main()
    test_skips_semantic_analysis_on_syntax_error()
    print("All P3-1 scoped symbol table & Pass 1 tests passed!")
