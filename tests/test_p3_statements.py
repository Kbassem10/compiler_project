import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.parse_tree import LeafNode, ParseNode
from src.parser import parse
from src.scoped_symbol_table import ERROR_TYPE
from src.semantic_analyzer import SemanticAnalyzer, SemanticResult, analyze
from src.token_type import TokenType

try:
    import src.semantic_types  # noqa: F401

    _HAS_P3_2 = True
except ImportError:
    _HAS_P3_2 = False


def _stub_check_expression(analyzer: SemanticAnalyzer, node: ParseNode) -> str:
    """Minimal expression typer used only if P3-2 (src/semantic_types.py) is not merged yet."""
    leaves: list[LeafNode] = []

    def collect(n: ParseNode | LeafNode) -> None:
        if isinstance(n, LeafNode):
            leaves.append(n)
            return
        for c in n.children:
            collect(c)

    collect(node)
    if any(leaf.token.type is TokenType.LOGOP for leaf in leaves):
        node.inferred_type = "boolean"
        return "boolean"

    types: list[str] = []
    for leaf in leaves:
        tok = leaf.token
        if tok.type is TokenType.NUMBER:
            types.append("float" if "." in tok.lexeme else "int")
        elif tok.type is TokenType.STRING:
            types.append("char" if tok.lexeme.startswith("'") else "String")
        elif tok.type is TokenType.BOOLEAN and tok.lexeme in ("true", "false"):
            types.append("boolean")
        elif tok.type is TokenType.IDENTIFIER:
            sym = analyzer.table.lookup(tok.lexeme)
            if sym is None:
                analyzer.add_error(
                    f"Semantic Error: Undeclared variable '{tok.lexeme}' "
                    f"at line {tok.line}, column {tok.column}.",
                    tok.line,
                    tok.column,
                )
                types.append(ERROR_TYPE)
            else:
                leaf.inferred_type = sym.data_type
                leaf.symbol_ref = sym.ref_id()
                types.append(sym.data_type)

    if not types:
        return ERROR_TYPE
    if ERROR_TYPE in types:
        res_type = ERROR_TYPE
    elif "String" in types:
        res_type = "String"
    elif "float" in types:
        res_type = "float"
    else:
        res_type = types[0]
    node.inferred_type = res_type
    return res_type


def run_analyze(source: str) -> SemanticResult:
    if _HAS_P3_2:
        return analyze(source)
    tree, lex_errors, parse_errors = parse(source)
    analyzer = SemanticAnalyzer(tree)
    analyzer.check_expression = lambda expr: _stub_check_expression(analyzer, expr)  # type: ignore[method-assign]
    if not lex_errors and not parse_errors:
        analyzer.analyze()
    return SemanticResult(
        tree=tree,
        symbol_table=analyzer.table,
        lex_errors=lex_errors,
        parse_errors=parse_errors,
        semantic_errors=analyzer.errors,
    )


def _find_nodes(root: ParseNode, rule: str) -> list[ParseNode]:
    found: list[ParseNode] = []
    if root.rule == rule:
        found.append(root)
    for child in root.children:
        if isinstance(child, ParseNode):
            found.extend(_find_nodes(child, rule))
    return found


def test_var_decl_types_and_redeclaration():
    valid_src = """
    class App {
        int x;
        public static void main(String[] args) {
            int a = 10;
            float b = a;
            float c = 2.5;
            boolean ok = true;
            char ch = 'z';
            String name = "Ali";
            int x = 5;
            {
                int localOnly = 1;
            }
            {
                int localOnly = 2;
            }
        }
    }
    """
    res = run_analyze(valid_src)
    assert res.lex_errors == [] and res.parse_errors == []
    assert res.semantic_errors == [], res.semantic_errors

    var_decls = _find_nodes(res.tree, "VarDecl")
    assert var_decls[0].inferred_type == "int"
    assert var_decls[1].inferred_type == "float"

    bad_src = """
    class Bad {
        public static void main() {
            int a = "hello";
            int b = 3.14;
            int a = 5;
            {
                int b = 1;
            }
        }
    }
    """
    res_bad = run_analyze(bad_src)
    msgs = [e.message for e in res_bad.semantic_errors]
    assert any("Variable 'a' is declared as int, but a String value was provided." in m for m in msgs)
    assert any("Variable 'b' is declared as int, but a float value was provided." in m for m in msgs)
    assert any("Variable 'a' is already declared in this scope" in m for m in msgs)
    assert any("Variable 'b' is already declared in this scope" in m for m in msgs)


def test_var_decl_redeclares_parameter():
    src = """
    class ParamDup {
        void work(int p) {
            int p = 1;
        }
        public static void main() {
        }
    }
    """
    res = run_analyze(src)
    assert len(res.semantic_errors) == 1
    assert "Variable 'p' is already declared in this scope" in res.semantic_errors[0].message


def test_assign_stmt_and_array_assignments():
    valid_src = """
    class AssignOk {
        int field;
        void run(int[] nums, float[] floats) {
            int x;
            x = 1;
            field = x;
            float y;
            y = x;
            nums[0] = 42;
            floats[x] = 7;
        }
        public static void main() {
        }
    }
    """
    res = run_analyze(valid_src)
    assert res.lex_errors == [] and res.parse_errors == []
    assert res.semantic_errors == [], res.semantic_errors

    assigns = _find_nodes(res.tree, "AssignStmt")
    assert assigns[0].inferred_type == "int"
    assert assigns[3].inferred_type == "int"  # nums[0] element type is int
    assert assigns[4].inferred_type == "float"  # floats[x] element type is float

    bad_src = """
    class AssignBad {
        void run(int[] nums) {
            int x = 0;
            unknownVar = 5;
            x = 2.5;
            x[0] = 1;
            nums["bad"] = 1;
            nums[0] = "nope";
        }
        public static void main() {
        }
    }
    """
    res_bad = run_analyze(bad_src)
    msgs = [e.message for e in res_bad.semantic_errors]
    assert any("Undeclared variable 'unknownVar'" in m for m in msgs)
    # Undeclared target should NOT cause a cascading type mismatch
    assert not any("unknownVar" in m and "Type mismatch" in m for m in msgs)
    assert any("Variable 'x' is declared as int, but a float value was provided." in m for m in msgs)
    assert any("Cannot index non-array variable 'x'" in m for m in msgs)
    assert any("Array index must be of type 'int', but got 'String'" in m for m in msgs)
    assert any("Array element of 'nums' has type int, but a String value was provided." in m for m in msgs)


def test_control_flow_conditions_and_for_scope():
    valid_src = """
    class Loops {
        public static void main() {
            int sum = 0;
            if (sum == 0) {
                sum = 1;
            } else {
                sum = 2;
            }
            while (sum < 5) {
                sum = sum + 1;
            }
            for (int i = 0; i < 3; i = i + 1) {
                sum = sum + i;
            }
            for (int i = 0; i < 2; i = i + 1) {
                sum = sum + i;
            }
        }
    }
    """
    res = run_analyze(valid_src)
    assert res.lex_errors == [] and res.parse_errors == []
    assert res.semantic_errors == [], res.semantic_errors

    # For-loop scopes must be archived in all_scopes
    block_scopes = [s for s in res.symbol_table.all_scopes if s.kind == "block"]
    assert len(block_scopes) >= 2

    leak_and_cond_src = """
    class BadLoops {
        public static void main() {
            if (10) {
            }
            while ("yes") {
            }
            for (int i = 0; i; i = i + 1) {
            }
            i = 5;
        }
    }
    """
    res_bad = run_analyze(leak_and_cond_src)
    msgs = [e.message for e in res_bad.semantic_errors]
    assert any("Condition in 'if' statement must be of type 'boolean', but got 'int'" in m for m in msgs)
    assert any("Condition in 'while' statement must be of type 'boolean', but got 'String'" in m for m in msgs)
    assert any("Condition in 'for' statement must be of type 'boolean', but got 'int'" in m for m in msgs)
    assert any("Undeclared variable 'i'" in m for m in msgs)


def test_return_stmt_and_definite_return_paths():
    valid_src = """
    class Returns {
        void doNothing() {
            if (true) {
                return;
            }
        }
        float widen(int a) {
            return a;
        }
        int sign(int x) {
            if (x > 0) {
                return 1;
            } else if (x < 0) {
                return -1;
            } else {
                return 0;
            }
        }
        int inBlock() {
            {
                return 9;
            }
        }
        public static void main() {
        }
    }
    """
    res = run_analyze(valid_src)
    assert res.lex_errors == [] and res.parse_errors == []
    assert res.semantic_errors == [], res.semantic_errors

    bad_src = """
    class BadReturns {
        void v() {
            return 1;
        }
        int bare() {
            return;
        }
        int wrongType() {
            return 3.5;
        }
        int emptyBody() {
        }
        int missingElse(int x) {
            if (x > 0) {
                return 1;
            }
        }
        int onlyInWhile(int x) {
            while (x > 0) {
                return 1;
            }
        }
        int onlyInFor() {
            for (int i = 0; i < 3; i = i + 1) {
                return i;
            }
        }
        public static void main() {
        }
    }
    """
    res_bad = run_analyze(bad_src)
    msgs = [e.message for e in res_bad.semantic_errors]
    assert any("Void method 'v' cannot return a value" in m for m in msgs)
    assert any("Missing return value in method 'bare' expecting 'int'" in m for m in msgs)
    assert any("Return type mismatch in method 'wrongType'" in m and "Expected 'int', but got 'float'" in m for m in msgs)
    assert any("Method 'emptyBody' with return type 'int' must return a value on all control-flow paths" in m for m in msgs)
    assert any("Method 'missingElse' with return type 'int' must return a value on all control-flow paths" in m for m in msgs)
    assert any("Method 'onlyInWhile' with return type 'int' must return a value on all control-flow paths" in m for m in msgs)
    assert any("Method 'onlyInFor' with return type 'int' must return a value on all control-flow paths" in m for m in msgs)


def test_full_analyze_integration():
    # Direct call to top-level analyze() (works both before and after P3-2 merges)
    src = """
    class Counter {
        int total;
        int add(int x) {
            int next = total;
            if (true) {
                return next;
            } else {
                return x;
            }
        }
        public static void main(String[] args) {
            int count = 0;
            for (int i = 0; i < 5; i = i + 1) {
                count = i;
            }
        }
    }
    """
    res = analyze(src)
    assert res.lex_errors == []
    assert res.parse_errors == []
    assert res.semantic_errors == [], res.semantic_errors


if __name__ == "__main__":
    test_var_decl_types_and_redeclaration()
    test_var_decl_redeclares_parameter()
    test_assign_stmt_and_array_assignments()
    test_control_flow_conditions_and_for_scope()
    test_return_stmt_and_definite_return_paths()
    test_full_analyze_integration()
    print("All P3-3 statement semantics & return-path tests passed!")
