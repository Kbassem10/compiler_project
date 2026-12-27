from dataclasses import dataclass
from .errors import LexicalError, ParseError, SemanticError
from .parse_tree import LeafNode, ParseNode
from .parser import parse
from .scoped_symbol_table import (
    ERROR_TYPE,
    Scope,
    ScopedSymbolTable,
    SemanticSymbol,
    is_assignable,
)
from .token_type import TokenType


@dataclass
class SemanticResult:
    tree: ParseNode
    symbol_table: ScopedSymbolTable
    lex_errors: list[LexicalError]
    parse_errors: list[ParseError]
    semantic_errors: list[SemanticError]


def find_child(node: ParseNode, rule: str) -> ParseNode | None:
    for child in node.children:
        if isinstance(child, ParseNode) and child.rule == rule:
            return child
    return None


def find_children(node: ParseNode, rule: str) -> list[ParseNode]:
    return [c for c in node.children if isinstance(c, ParseNode) and c.rule == rule]


def find_leaf(node: ParseNode, token_type: TokenType) -> LeafNode | None:
    for child in node.children:
        if isinstance(child, LeafNode) and child.token.type is token_type:
            return child
    return None


def extract_type_name(node: ParseNode | None) -> str:
    if node is None:
        return ERROR_TYPE
    if node.rule == "ReturnType":
        if find_leaf(node, TokenType.VOID) is not None:
            return "void"
        type_child = find_child(node, "Type")
        return extract_type_name(type_child)

    base_node = find_child(node, "BaseType")
    if base_node is None or not base_node.children:
        return ERROR_TYPE
    base_leaf = base_node.children[0]
    if not isinstance(base_leaf, LeafNode):
        return ERROR_TYPE
    base_name = base_leaf.token.lexeme
    if find_leaf(node, TokenType.LSQU) is not None:
        return f"{base_name}[]"
    return base_name


def extract_modifiers(mod_node: ParseNode | None) -> list[str]:
    if mod_node is None:
        return []
    return [c.token.lexeme for c in mod_node.children if isinstance(c, LeafNode)]


def extract_method_name(name_node: ParseNode | None) -> LeafNode | None:
    if name_node is None:
        return None
    for child in name_node.children:
        if isinstance(child, LeafNode):
            return child
    return None


def extract_params(param_list: ParseNode | None) -> list[tuple[str, LeafNode, ParseNode]]:
    if param_list is None:
        return []
    result: list[tuple[str, LeafNode, ParseNode]] = []
    for param_node in find_children(param_list, "Param"):
        type_node = find_child(param_node, "Type")
        ident_leaf = find_leaf(param_node, TokenType.IDENTIFIER)
        if ident_leaf is not None:
            result.append((extract_type_name(type_node), ident_leaf, param_node))
    return result


class SemanticAnalyzer:
    def __init__(self, tree: ParseNode):
        self.tree = tree
        self.table = ScopedSymbolTable()
        self.errors: list[SemanticError] = []
        self.current_class: str | None = None
        self.current_method: SemanticSymbol | None = None
        self._block_counter = 0
        # Save Pass 1 scopes and method symbols so Pass 2 reuses them without duplicating entries
        self._class_scopes: dict[int, Scope] = {}
        self._method_symbols: dict[int, SemanticSymbol] = {}

    def add_error(self, message: str, line: int, column: int) -> SemanticError:
        err = SemanticError(message, line, column)
        self.errors.append(err)
        return err

    def next_block_name(self) -> str:
        self._block_counter += 1
        return f"block#{self._block_counter}"

    def analyze(self) -> list[SemanticError]:
        self._pass1_register_declarations()
        self._check_main_entry_point()
        self._pass2_check_bodies()
        return self.errors

    def _pass1_register_declarations(self) -> None: # Register class, field, and method declarations in the symbol table
        for class_node in find_children(self.tree, "ClassDecl"):
            name_leaf = find_leaf(class_node, TokenType.IDENTIFIER)
            if name_leaf is None:
                continue
            class_name = name_leaf.token.lexeme
            line = name_leaf.token.line
            col = name_leaf.token.column

            class_sym = SemanticSymbol(
                name=class_name,
                kind="class",
                data_type=class_name,
                scope_name=self.table.current.name,
                line=line,
                column=col,
            )
            existing = self.table.define(class_sym)
            if existing is not None:
                self.add_error(
                    f"Semantic Error: Class '{class_name}' is already declared in this scope "
                    f"at line {line}, column {col} (first declared at line {existing.line}).",
                    line,
                    col,
                )
            else:
                name_leaf.inferred_type = class_name
                name_leaf.symbol_ref = class_sym.ref_id()

            class_scope = self.table.enter_scope(f"class:{class_name}", "class")
            self._class_scopes[id(class_node)] = class_scope

            member_list = find_child(class_node, "MemberList")
            if member_list is not None:
                for member in find_children(member_list, "Member"):
                    field_node = find_child(member, "FieldDecl")
                    if field_node is not None:
                        self._register_field(field_node)
                        continue
                    method_node = find_child(member, "MethodDecl")
                    if method_node is not None:
                        self._register_method(method_node)

            self.table.exit_scope()

    def _register_field(self, field_node: ParseNode) -> None:
        type_node = find_child(field_node, "Type")
        ident_leaf = find_leaf(field_node, TokenType.IDENTIFIER)
        if ident_leaf is None:
            return

        field_type = extract_type_name(type_node)
        field_name = ident_leaf.token.lexeme
        line = ident_leaf.token.line
        col = ident_leaf.token.column

        sym = SemanticSymbol(
            name=field_name,
            kind="field",
            data_type=field_type,
            scope_name=self.table.current.name,
            line=line,
            column=col,
        )
        existing = self.table.define(sym)
        if existing is not None:
            self.add_error(
                f"Semantic Error: Variable '{field_name}' is already declared in this scope "
                f"at line {line}, column {col} (first declared at line {existing.line}).",
                line,
                col,
            )
        else:
            field_node.inferred_type = field_type
            ident_leaf.inferred_type = field_type
            ident_leaf.symbol_ref = sym.ref_id()

    def _register_method(self, method_node: ParseNode) -> None:
        ret_node = find_child(method_node, "ReturnType")
        name_node = find_child(method_node, "MethodName")
        param_list = find_child(method_node, "ParamList")
        name_leaf = extract_method_name(name_node)
        if name_leaf is None:
            return

        return_type = extract_type_name(ret_node)
        method_name = name_leaf.token.lexeme
        params = extract_params(param_list)
        param_types = [ptype for ptype, _, _ in params]
        line = name_leaf.token.line
        col = name_leaf.token.column

        sym = SemanticSymbol(
            name=method_name,
            kind="method",
            data_type=return_type,
            scope_name=self.table.current.name,
            line=line,
            column=col,
            param_types=param_types,
            return_type=return_type,
        )
        existing = self.table.define(sym)
        if existing is not None:
            self.add_error(
                f"Semantic Error: Method '{method_name}' is already declared in this scope "
                f"at line {line}, column {col} (first declared at line {existing.line}).",
                line,
                col,
            )
        else:
            method_node.inferred_type = return_type
            name_leaf.inferred_type = return_type
            name_leaf.symbol_ref = sym.ref_id()

        self._method_symbols[id(method_node)] = sym

    def _check_main_entry_point(self) -> None: # Check that the program contains a valid 'public static void main' method
        for class_node in find_children(self.tree, "ClassDecl"):
            member_list = find_child(class_node, "MemberList")
            if member_list is None:
                continue
            for member in find_children(member_list, "Member"):
                method_node = find_child(member, "MethodDecl")
                if method_node is None:
                    continue
                if self._is_valid_main(method_node):
                    return

        first_tok = self.tree.first_token()
        line = first_tok.line if first_tok is not None else 1
        col = first_tok.column if first_tok is not None else 1
        self.add_error(
            f"Semantic Error: Program must contain a 'public static void main' method "
            f"at line {line}, column {col}.",
            line,
            col,
        )

    def _is_valid_main(self, method_node: ParseNode) -> bool:
        name_leaf = extract_method_name(find_child(method_node, "MethodName"))
        if name_leaf is None or name_leaf.token.lexeme != "main":
            return False
        mods = extract_modifiers(find_child(method_node, "Modifiers"))
        if "public" not in mods or "static" not in mods:
            return False
        return_type = extract_type_name(find_child(method_node, "ReturnType"))
        if return_type != "void":
            return False
        params = extract_params(find_child(method_node, "ParamList"))
        param_types = [ptype for ptype, _, _ in params]
        return param_types == [] or param_types == ["String[]"]

    def _pass2_check_bodies(self) -> None: # Check the bodies of methods and field initializers for semantic correctness
        for class_node in find_children(self.tree, "ClassDecl"):
            class_scope = self._class_scopes.get(id(class_node))
            name_leaf = find_leaf(class_node, TokenType.IDENTIFIER)
            if class_scope is None or name_leaf is None:
                continue

            self.current_class = name_leaf.token.lexeme
            self.table.current = class_scope

            member_list = find_child(class_node, "MemberList")
            if member_list is not None:
                for member in find_children(member_list, "Member"):
                    field_node = find_child(member, "FieldDecl")
                    if field_node is not None:
                        self._check_field_initializer(field_node)
                        continue
                    method_node = find_child(member, "MethodDecl")
                    if method_node is not None:
                        self._check_method(method_node)

            self.current_class = None
            self.table.current = self.table.global_scope

    def _check_field_initializer(self, field_node: ParseNode) -> None:
        expr_node = find_child(field_node, "Expression")
        if expr_node is None:
            return
        ident_leaf = find_leaf(field_node, TokenType.IDENTIFIER)
        type_node = find_child(field_node, "Type")
        if ident_leaf is None:
            return

        declared_type = extract_type_name(type_node)
        init_type = self.check_expression(expr_node)
        if not is_assignable(declared_type, init_type):
            tok = ident_leaf.token
            self.add_error(
                f"Semantic Error: Type mismatch at line {tok.line}, column {tok.column}. "
                f"Variable '{tok.lexeme}' is declared as {declared_type}, "
                f"but a {init_type} value was provided.",
                tok.line,
                tok.column,
            )

    def _check_method(self, method_node: ParseNode) -> None:
        method_sym = self._method_symbols.get(id(method_node))
        if method_sym is None:
            return

        scope_name = f"method:{self.current_class}.{method_sym.name}"
        self.table.enter_scope(scope_name, "method")
        self.current_method = method_sym

        param_list = find_child(method_node, "ParamList")
        for param_type, ident_leaf, param_node in extract_params(param_list):
            tok = ident_leaf.token
            param_sym = SemanticSymbol(
                name=tok.lexeme,
                kind="parameter",
                data_type=param_type,
                scope_name=self.table.current.name,
                line=tok.line,
                column=tok.column,
            )
            existing = self.table.define(param_sym)
            if existing is not None:
                self.add_error(
                    f"Semantic Error: Parameter '{tok.lexeme}' is already declared in this scope "
                    f"at line {tok.line}, column {tok.column} (first declared at line {existing.line}).",
                    tok.line,
                    tok.column,
                )
            else:
                param_node.inferred_type = param_type
                ident_leaf.inferred_type = param_type
                ident_leaf.symbol_ref = param_sym.ref_id()

        block_node = find_child(method_node, "Block")
        if block_node is not None:
            self.check_method_body(method_node, block_node, method_sym)

        self.current_method = None
        self.table.exit_scope()

    def check_expression(self, expr_node: ParseNode) -> str:
        # Hook for P3-2 (src/semantic_types.py)
        try:
            from .semantic_types import check_expression as _check_expression

            return _check_expression(self, expr_node)
        except ImportError:
            return ERROR_TYPE

    def check_method_body(
        self,
        method_node: ParseNode,
        block_node: ParseNode,
        method_sym: SemanticSymbol,
    ) -> None:
        # Hook for P3-3 (src/semantic_statements.py)
        try:
            from .semantic_statements import check_method_body as _check_method_body

            _check_method_body(self, method_node, block_node, method_sym)
        except ImportError:
            pass


def analyze(source: str) -> SemanticResult:
    tree, lex_errors, parse_errors = parse(source)
    analyzer = SemanticAnalyzer(tree)
    if not lex_errors and not parse_errors:
        analyzer.analyze()
    return SemanticResult(
        tree=tree,
        symbol_table=analyzer.table,
        lex_errors=lex_errors,
        parse_errors=parse_errors,
        semantic_errors=analyzer.errors,
    )
