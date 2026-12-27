from dataclasses import dataclass, field

PRIMITIVE_TYPES = {"int", "float", "boolean", "char", "String", "void"}
ARRAY_TYPES = {"int[]", "float[]", "boolean[]", "char[]", "String[]"}
NUMERIC_TYPES = {"int", "float"}
ERROR_TYPE = "<error>"

# checks if the type name is a primitive type
def is_numeric(type_name: str) -> bool:
    return type_name in NUMERIC_TYPES

# checks if the type name is a primitive type or an array of primitive types
def is_array_type(type_name: str) -> bool:
    return type_name.endswith("[]")

# checks if the type name is a primitive type or an array of primitive types
def element_type(type_name: str) -> str | None:
    if type_name.endswith("[]"):
        return type_name[:-2]
    return None


def is_assignable(target: str, source: str) -> bool:
    if target == ERROR_TYPE or source == ERROR_TYPE:
        return True
    if target == source:
        return True
    # Allow implicit widening from int to float (narrowing float -> int is rejected)
    if target == "float" and source == "int":
        return True
    return False


def _method_key(name: str, param_types: list[str] | None) -> str:
    params = ",".join(param_types or [])
    return f"{name}({params})"


@dataclass
class SemanticSymbol:
    name: str
    kind: str  # "class" | "field" | "method" | "parameter" | "variable"
    data_type: str
    scope_name: str
    line: int
    column: int
    param_types: list[str] | None = None
    return_type: str | None = None

    def ref_id(self) -> str:
        return f"{self.scope_name}:{self.name}@{self.line}:{self.column}"


@dataclass
class Scope:
    name: str
    kind: str  # "global" | "class" | "method" | "block"
    parent: "Scope | None" = None
    entries: dict[str, SemanticSymbol] = field(default_factory=dict)


class ScopedSymbolTable:
    def __init__(self):
        self.global_scope = Scope("global", "global", None)
        self.current: Scope = self.global_scope
        # Keep every created scope archived here so popped scopes still appear in the final dump
        self.all_scopes: list[Scope] = [self.global_scope]
        self.class_scopes: dict[str, Scope] = {}

    def enter_scope(self, name: str, kind: str) -> Scope:
        scope = Scope(name=name, kind=kind, parent=self.current)
        self.current = scope
        self.all_scopes.append(scope)
        if kind == "class":
            class_name = name.split(":", 1)[1] if ":" in name else name
            if class_name not in self.class_scopes:
                self.class_scopes[class_name] = scope
        return scope

    def exit_scope(self) -> Scope:
        exited = self.current
        if self.current.parent is not None:
            self.current = self.current.parent
        return exited

    def define(self, symbol: SemanticSymbol) -> SemanticSymbol | None:
        if symbol.kind == "method":
            key = _method_key(symbol.name, symbol.param_types)
            if key in self.current.entries:
                return self.current.entries[key]
            self.current.entries[key] = symbol
            return None

        key = symbol.name
        if symbol.kind in ("variable", "parameter"):
            # Local vars/params may shadow a class field, but not anything in the same method
            scope: Scope | None = self.current
            while scope is not None and scope.kind in ("block", "method"):
                if key in scope.entries:
                    return scope.entries[key]
                scope = scope.parent
            self.current.entries[key] = symbol
            return None

        if key in self.current.entries:
            return self.current.entries[key]
        self.current.entries[key] = symbol
        return None

    def lookup(self, name: str) -> SemanticSymbol | None:
        scope: Scope | None = self.current
        while scope is not None:
            if name in scope.entries:
                return scope.entries[name]
            scope = scope.parent
        return None

    def lookup_in_scope(self, scope: Scope, name: str) -> SemanticSymbol | None:
        if name in scope.entries:
            return scope.entries[name]
        for sym in scope.entries.values():
            if sym.kind == "method" and sym.name == name:
                return sym
        return None

    def get_class_scope(self, class_name: str) -> Scope | None:
        return self.class_scopes.get(class_name)

    def current_class_scope(self) -> Scope | None:
        scope: Scope | None = self.current
        while scope is not None:
            if scope.kind == "class":
                return scope
            scope = scope.parent
        return None

    def lookup_method(self, class_name: str | None, method_name: str) -> list[SemanticSymbol]:
        if class_name is not None:
            target = self.class_scopes.get(class_name)
        else:
            target = self.current_class_scope()
        if target is None:
            return []
        return [
            sym
            for sym in target.entries.values()
            if sym.kind == "method" and sym.name == method_name
        ]
