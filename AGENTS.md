# AGENTS.md — System Architecture, Context & Compiler Implementation Guide

This document serves as the authoritative architectural blueprint, frozen-contract specification, and team execution playbook for the **Mini Java Compiler** (`mini-java-compiler`) in **CSCI415 — Compiler Design**.

Any AI coding assistant or team member working on this repository **MUST** follow every specification, contract, and protocol in this document.

> **How a team member uses this file with AI:**
> Paste `@AGENTS.md` into your AI chat and say:
> *"I am **[Your Name]**. Please execute my task **[Task ID, e.g., P2-2]** following all contracts, rules, and the Oral Defense Protocol in AGENTS.md."*

---

## 1. System Overview & Full Compiler Pipeline

The **Mini Java Compiler** is an educational compiler built **100% from scratch** in Python 3.10+ using **only the Python Standard Library** (no Lex, Yacc, Bison, ANTLR, PLY, Lark, or external type-checking libraries).

- **Phase 01 (DONE):** Lexical Analyzer (Scanner + Flat Identifier Symbol Table)
- **Phase 02 (DONE):** Syntax Analyzer (Recursive Descent Parser + Concrete Parse Tree + Panic-Mode Recovery)
- **Phase 03 (DONE):** Semantic Analyzer (Hierarchical Scoped Symbol Table + Name/Scope/Type/Return-Path Checks + Annotated Parse Tree)

```
┌─────────────────────────────────────────────────────────────┐
│                       Source Code                           │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│              Phase 01: Lexical Analyzer (DONE)              │
│  FileCursor -> Sub-Scanners -> Token Stream + LexicalErrors │
└──────────────────────────────┬──────────────────────────────┘
                               │ list[Token] (ends with EOF)
                               ▼
┌─────────────────────────────────────────────────────────────┐
│            Phase 02: Syntax Analyzer (Recursive Descent)    │
│  Parser -> Concrete Parse Tree (ParseNode / LeafNode)       │
│         + ParseErrors with Panic-Mode Synchronization       │
└──────────────────────────────┬──────────────────────────────┘
                               │ ParseNode (Program root)
                               ▼
┌─────────────────────────────────────────────────────────────┐
│               Phase 03: Semantic Analyzer                   │
│  ScopedSymbolTable (archived scopes) + Type/Scope/Return    │
│  -> Annotated Parse Tree + Full Symbol Table Dump + Errors  │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. Core Developer & Agent Directives

### 2.1 Write Very Simple, Human-Style Code (Easiest Way Possible)
- **Choose the Easiest Way Possible:** Always pick the most direct, straightforward solution (plain `if/elif/else`, simple `while`/`for` loops, basic functions and small classes). Never use clever one-liners, deep inheritance, mixins, metaclasses, generators, `Protocol`/complex typing tricks, or unnecessary helper wrappers.
- **Sound Like a Human Student, Not an AI:** Write natural, clean Python (3.10+) that looks like a real CS student wrote it by hand. Use plain, obvious variable names (`tok`, `node`, `err`, `scope`, `left`, `right`) and short, linear functions that are effortless to read and explain in the professor's oral discussion.
- **Only Required Comments (Human Style):** Keep comments minimal and natural. Only add a short 1-line comment where a reader would genuinely pause (e.g., why we check `lexeme == "boolean"`, why we consume `;` in recovery, or how dangling-else binds). Do **NOT** write long docstrings on every function, section-banner ASCII comments, or comments that just restate the code.
- **Zero External Dependencies:** Python Standard Library only. Never import third-party parsing/regex/testing libraries.
- **Respect File Ownership:** Only create/edit files assigned to your task (unless fixing an agreed bug in a frozen contract with team consensus). Never break Phase 01 tests (`tests/verify.py` and `tests/test_task2..7.py`).

### 2.2 Self-Updating Documentation Mandate
Whenever any agent or developer completes or modifies a task, they **MUST** update both files before finishing:
1. **Update `AGENTS.md`:** Flip the task's status in Section 6 from `TODO` to `DONE` and note any verified edge cases.
2. **Update `README.md`:** Check off the completed task's checkbox (`- [ ]` → `- [x]`) under `## Task Roadmap & To-Do Checklist`, and keep run commands and the `src/` file tree aligned with the codebase.

### 2.3 Mandatory Understanding & Oral Defense Protocol (FOR ALL AI AGENTS)
The professor conducts a **mandatory oral discussion with ALL team members**. Therefore, whenever an AI assistant completes a task for a team member, the AI **MUST NOT** simply say "Done" and stop. The AI **MUST** end its response with:
1. **Plain-English Code Walkthrough (5–10 bullets):** Explain *what* each function/class does, *why* it was designed that way (e.g., why left recursion was removed, why scopes are archived), and *how* it connects to the adjacent compiler phases.
2. **Trace Example:** Walk through one concrete 5–8 line Mini Java snippet showing the exact execution path through the new code.
3. **Oral Defense Checkpoint (3 Questions):** Ask the student **3 short conceptual/code questions** specific to the code just written (e.g., *"What happens if a method is non-void and only returns inside an `if` without an `else`?"*). Wait for the student to answer or explain the answers if they ask, so they genuinely understand their code before the team discussion.

---

## 3. Phase 01 Frozen Contracts (DO NOT BREAK)

- **`TokenType`** (`src/token_type.py` — 31 members):
  - Class: `CLASS`, `PUBLIC`, `STATIC`, `VOID`, `MAIN`
  - Types: `INT`, `FLOAT`, `BOOLEAN`, `CHAR`, `STRING_TYPE`
  - Control: `IF`, `ELSE`, `WHILE`, `FOR`, `RETURN`
  - Literals/Names: `IDENTIFIER`, `NUMBER`, `STRING`
  - Operators: `ASSIGN` (`=`), `MATHOP` (`+`, `-`, `*`, `/`), `LOGOP` (`==`, `!=`, `<`, `>`, `<=`, `>=`)
  - Delimiters: `LPAR` `(`, `RPAR` `)`, `LCUR` `{`, `RCUR` `}`, `LSQU` `[`, `RSQU` `]`, `SEMICOLON` `;`, `COMMA` `,`, `DOT` `.`
  - Control: `EOF`
- **`Token`** (`src/token.py`): `@dataclass(frozen=True)` with `type: TokenType`, `lexeme: str`, `line: int`, `column: int` (1-indexed).
- **`LexicalError`** (`src/errors.py`): `@dataclass(frozen=True)` with `message: str`, `line: int`, `column: int`.
- **CRITICAL Phase 01 Quirks to Handle in Phase 02 & 03:**
  1. `"boolean"`, `"true"`, and `"false"` ALL have `TokenType.BOOLEAN` in `src/conventions.py`.
     - As a **Type**: check `tok.type is TokenType.BOOLEAN and tok.lexeme == "boolean"`.
     - As a **Boolean Literal**: check `tok.type is TokenType.BOOLEAN and tok.lexeme in ("true", "false")`.
  2. Both `"abc"` and `'a'` have `TokenType.STRING` in `src/scanners.py`.
     - In Phase 03: `"..."` is `String`; `'c'` (single character or valid single escape like `'\n'`, `'\t'`, `'\\'`, `'\''`) is `char`; empty `''` or multi-char `'ab'` is a semantic error.
  3. Phase 01 `Lexer.tokenize()` returns `(tokens, errors, symbol_table)` where `tokens` **always ends with `Token(TokenType.EOF, "", line, col)`** and never contains error objects. Phase 02 must still report `lexer.errors` and never crash on them.

---

## 4. Phase 02 Specification & Frozen Contracts (Syntax Analyzer)

### 4.1 Complete Formal Grammar (EBNF — LL-Friendly, No Left Recursion)

This grammar covers every required rule from the Phase 02 PDF, resolves **dangling-else** naturally in recursive descent (each `if` greedily consumes an immediate `else`), eliminates all **left recursion** via repetition, and supports 1D arrays (`int[]`, `a[i]`), unary `+/-`, method calls (`f()`, `a.b()`), and both `main()` and `main(String[] args)`.

```ebnf
Program        -> ClassDecl { ClassDecl } EOF
ClassDecl      -> CLASS IDENTIFIER LCUR MemberList RCUR
MemberList     -> { Member }
Member         -> FieldDecl | MethodDecl

Modifiers      -> { PUBLIC | STATIC }
BaseType       -> INT | FLOAT | BOOLEAN("boolean") | CHAR | STRING_TYPE
Type           -> BaseType [ LSQU RSQU ]
ReturnType     -> VOID | Type
MethodName     -> IDENTIFIER | MAIN

FieldDecl      -> Modifiers Type IDENTIFIER [ ASSIGN Expression ] SEMICOLON
MethodDecl     -> Modifiers ReturnType MethodName LPAR ParamList RPAR Block
ParamList      -> [ Param { COMMA Param } ]
Param          -> Type IDENTIFIER

Block          -> LCUR StmtList RCUR
StmtList       -> { Statement }

Statement      -> VarDecl SEMICOLON
                | AssignStmt SEMICOLON
                | ExprStmt SEMICOLON
                | ReturnStmt SEMICOLON
                | IfStmt
                | WhileStmt
                | ForStmt
                | Block

VarDecl        -> Type IDENTIFIER [ ASSIGN Expression ]
AssignStmt     -> IDENTIFIER [ LSQU Expression RSQU ] ASSIGN Expression
ExprStmt       -> Expression
ReturnStmt     -> RETURN [ Expression ]

IfStmt         -> IF LPAR Expression RPAR Statement [ ELSE Statement ]
WhileStmt      -> WHILE LPAR Expression RPAR Statement
ForStmt        -> FOR LPAR ForInit SEMICOLON [ Expression ] SEMICOLON ForUpdate RPAR Statement
ForInit        -> VarDecl | AssignStmt | ExprStmt | ε
ForUpdate      -> AssignStmt | ExprStmt | ε

Expression     -> Comparison
Comparison     -> Additive { LOGOP Additive }
Additive       -> Multiplicative { ("+" | "-") Multiplicative }
Multiplicative -> Unary { ("*" | "/") Unary }
Unary          -> ("+" | "-") Unary | Postfix
Postfix        -> Primary { CallSuffix | IndexSuffix | MemberSuffix }
CallSuffix     -> LPAR ArgList RPAR
IndexSuffix    -> LSQU Expression RSQU
MemberSuffix   -> DOT IDENTIFIER [ LPAR ArgList RPAR ]
ArgList        -> [ Expression { COMMA Expression } ]

Primary        -> NUMBER
                | STRING
                | BOOLEAN("true" | "false")
                | IDENTIFIER
                | LPAR Expression RPAR
```

**LL Disambiguation Rules (Simple, No Backtracking Needed):**
- **`Member`:** Parse `Modifiers`. If current token is `VOID` → `MethodDecl`. Otherwise parse `Type`, then `MethodName` (`IDENTIFIER` or `MAIN`). If next token is `LPAR` → finish as `MethodDecl`; else (it must be `IDENTIFIER`, not `MAIN`) → finish as `FieldDecl`.
- **`Statement`:**
  - `IF` → `IfStmt`, `WHILE` → `WhileStmt`, `FOR` → `ForStmt`, `RETURN` → `ReturnStmt SEMICOLON`, `LCUR` → `Block`.
  - Starts with `BaseType` (`INT`, `FLOAT`, `CHAR`, `STRING_TYPE`, or `BOOLEAN` with `lexeme == "boolean"`) → `VarDecl SEMICOLON`.
  - Otherwise: parse `Expression`. If next token is `ASSIGN` (`=`): verify LHS is a valid assignment target (`IDENTIFIER` or `IDENTIFIER[expr]`), consume `ASSIGN`, parse RHS `Expression`, wrap as `AssignStmt`, expect `SEMICOLON`. Else wrap as `ExprStmt`, expect `SEMICOLON`. (Use the same clean helper for `ForInit` and `ForUpdate`!)
- **Precedence (lowest to highest, all binary ops left-associative):**
  1. `Comparison`: `==`, `!=`, `<`, `>`, `<=`, `>=` (`LOGOP`)
  2. `Additive`: `+`, `-` (`MATHOP`)
  3. `Multiplicative`: `*`, `/` (`MATHOP`)
  4. `Unary`: unary `+`, `-` (right-associative)
  5. `Postfix`: `f(...)`, `a[i]`, `a.b`, `a.b(...)` (left-associative)
  6. `Primary`: literals, `IDENTIFIER`, `( Expression )`

### 4.2 Frozen Data Contracts (Phase 02)

#### `ParseNode` and `LeafNode` (`src/parse_tree.py`)
```python
@dataclass
class LeafNode:
    token: Token
    inferred_type: str | None = None      # Filled by Phase 03
    symbol_ref: str | None = None         # Filled by Phase 03, e.g. "main:age@3:13"

@dataclass
class ParseNode:
    rule: str                             # Grammar non-terminal name, e.g. "ClassDecl", "IfStmt"
    children: list["ParseNode | LeafNode"] = field(default_factory=list)
    inferred_type: str | None = None      # Filled by Phase 03 for expression/declaration nodes
    symbol_ref: str | None = None         # Filled by Phase 03 for identifier/call nodes
```
- `ParseNode` preserves the exact grammar derivation for Phase 02 AND carries `inferred_type` + `symbol_ref` directly for Phase 03's Annotated Parse Tree.
- Helper methods on `ParseNode`: `add(child)`, `first_token() -> Token | None`.

#### `ParseError` and `SemanticError` (`src/errors.py`)
*Note: Named `ParseError` (not `SyntaxError`) to avoid shadowing Python's built-in `SyntaxError` exception.*
```python
@dataclass(frozen=True)
class ParseError:
    message: str
    line: int
    column: int

@dataclass(frozen=True)
class SemanticError:
    message: str
    line: int
    column: int
```

### 4.3 Exact Phase 02 Output & Error Format (Rubric-Critical)
- **Error Message Format:**
  `Syntax Error: Expected '<expected>' at line <L>, column <C>, but found '<found>'.`
  - Example: `Syntax Error: Expected ';' at line 5, column 12, but found '}'.`
  - For EOF, display `'EOF'` as `<found>`.
- **Panic-Mode Synchronization Set:**
  `SEMICOLON`, `RCUR`, `IF`, `WHILE`, `FOR`, `RETURN`, `CLASS`, `PUBLIC`, `STATIC`, `VOID`, `INT`, `FLOAT`, `CHAR`, `STRING_TYPE`, `BOOLEAN("boolean")`, `EOF`.
  - If synchronizing on `SEMICOLON`, consume the `;` so the next statement starts cleanly.
  - If synchronizing on `RCUR` or a statement/member starter, do **not** consume it so the enclosing rule can handle it.
- **Success Output (when `lex_errors` and `parse_errors` are both empty):**
  ```
  Syntax Analysis Successful.

  Program
    ClassDecl
      CLASS "class" (1:1)
      IDENTIFIER "Student" (1:7)
      ...
  ```
- **Error Output (when lexical or syntax errors exist):**
  - Print all lexical errors first (if any), then all syntax errors in source order. Do **NOT** print `Syntax Analysis Successful.`.

---

## 5. Phase 03 Specification & Frozen Contracts (Semantic Analyzer)

### 5.1 Frozen Type System Constants (`src/scoped_symbol_table.py`)
- Primitive types: `"int"`, `"float"`, `"boolean"`, `"char"`, `"String"`, `"void"`
- 1D Array types: `"int[]"`, `"float[]"`, `"boolean[]"`, `"char[]"`, `"String[]"`
- Special error-recovery type: `ERROR_TYPE = "<error>"` (compatible with everything to prevent cascading errors).
- **Type Compatibility (`is_assignable(target, source)`):**
  - `True` if `target == ERROR_TYPE` or `source == ERROR_TYPE`
  - `True` if `target == source`
  - `True` if `target == "float"` and `source == "int"` (implicit widening `int → float`)
  - `False` otherwise (`float → int` is an error!).

### 5.2 Frozen Scoped Symbol Table Contract (`src/scoped_symbol_table.py`)
```python
@dataclass
class SemanticSymbol:
    name: str
    kind: str                             # "class" | "field" | "method" | "parameter" | "variable"
    data_type: str                        # e.g. "int", "float", "String", "int[]", "void", or class name
    scope_name: str                       # e.g. "global", "class:Student", "method:Student.main", "block#1"
    line: int
    column: int
    param_types: list[str] | None = None  # Only for kind == "method"
    return_type: str | None = None        # Only for kind == "method"

    def ref_id(self) -> str:
        return f"{self.scope_name}:{self.name}@{self.line}:{self.column}"
```
- **`Scope`:** Holds `name: str`, `kind: str` (`"global" | "class" | "method" | "block"`), `parent: Scope | None`, `entries: dict[str, SemanticSymbol]` (insertion-ordered; methods may also be keyed cleanly by name or `(name, tuple(param_types))` — keep one entry per unique signature).
- **`ScopedSymbolTable`:**
  - `enter_scope(name: str, kind: str) -> Scope` — creates child scope, pushes it as `current`, **and appends it to `self.all_scopes`** so popped scopes are archived for the final Symbol Table Dump!
  - `exit_scope() -> Scope` — restores `current = current.parent` (never deletes the scope from `all_scopes`).
  - `define(symbol: SemanticSymbol) -> SemanticSymbol | None` — checks for redeclaration in the current scope (and for local variables/parameters, checks enclosing block/method scopes within the **same method**, since a local variable may shadow a class field, but **may NOT** redeclare a parameter or another local variable of the same method). Returns the existing conflicting symbol if duplicate, else inserts and returns `None`.
  - `lookup(name: str) -> SemanticSymbol | None` — walks from `current` up through `parent` links to global scope.
  - `lookup_in_scope(scope: Scope, name: str) -> SemanticSymbol | None` — direct lookup in a specific scope (used for class member/method calls like `ClassName.method()`).
  - `lookup_method(class_name: str | None, method_name: str) -> list[SemanticSymbol]` — finds declared method(s) in current class (or specified class).

### 5.3 Complete Semantic Rules Checklist (All Required for Full Marks)

#### Identifier & Scope Verification
1. **Declaration Before Use:** Every variable, field, or parameter used in an expression or assignment must be declared in the current or an enclosing scope.
2. **Scope Rules:** Variables declared inside a block, method, or `for`-loop header (`ForInit`) live in that scope and are inaccessible after leaving it.
3. **Redeclaration Rules:**
   - No duplicate class names in global scope.
   - No duplicate field names in the same class.
   - No duplicate methods with the same name and parameter-type signature in the same class.
   - No duplicate parameter names in the same method.
   - Local variable **MAY shadow a class field**, but **MAY NOT** redeclare a parameter or another local variable in the same method (including enclosing blocks of the same method).
4. **Method Existence & Entry Point:**
   - Every called method must be declared (check current class, or target class for `ClassName.method(...)`).
   - Program must contain at least one `public static void main` method (either `main()` or `main(String[] args)`) in at least one class.

#### Type Checking
1. **Declaration Type Consistency:** Initializer type must be `is_assignable(declared_type, init_type)`.
   - Literal types: `NUMBER` without `.` → `"int"`; `NUMBER` with `.` → `"float"`; double-quoted `STRING` → `"String"`; single-quoted single-char `STRING` (including valid escapes like `'\n'`) → `"char"`; `BOOLEAN` (`true`/`false`) → `"boolean"`.
2. **Assignment Compatibility:** `x = expr;` and `arr[i] = expr;` require `is_assignable(lhs_type, rhs_type)`. `float` → `int` is an error.
3. **Operator Type Checking:**
   - **`MATHOP` (`-`, `*`, `/`):** Both operands must be numeric (`int` or `float`). Result is `"float"` if either is `"float"`, else `"int"`.
   - **`MATHOP` (`+`):**
     - Both numeric (`int`/`float`) → `"float"` if either is `"float"`, else `"int"`.
     - **String Concatenation (ENABLED — must be documented in Phase 03 Report):** If either operand is `"String"` and the other is `"String"`, `"int"`, `"float"`, `"boolean"`, or `"char"` → result is `"String"`.
     - Otherwise → semantic type mismatch error (`ERROR_TYPE`).
   - **Unary `+` / `-`:** Operand must be numeric (`int` or `float`); result has same type.
   - **`LOGOP`:**
     - `<`, `>`, `<=`, `>=`: Both operands must be numeric (`int` or `float`); result is `"boolean"`.
     - `==`, `!=`: Both operands must be compatible (both numeric, or same type e.g. `boolean`/`char`/`String`); result is `"boolean"`.
4. **Condition Types:** Conditions in `if`, `while`, and `for` (when present) MUST have type `"boolean"`.
5. **Return Type Consistency & Definite Return:**
   - In a `void` method: `return;` is valid; `return expr;` is a semantic error.
   - In a non-`void` method: `return;` (bare) is a semantic error; `return expr;` requires `is_assignable(return_type, expr_type)`.
   - Every non-`void` method MUST guarantee a return on **all control-flow paths** (e.g., direct `return`, or `if (...) { return ...; } else { return ...; }`).
6. **Method Call Checking:** Argument count must match parameter count, and each argument type must satisfy `is_assignable(param_type, arg_type)`.
7. **Array Checking:** Indexing `a[i]` requires `a` to have an array type (`T[]`, yielding element type `T`) and `i` to have type `"int"`.

### 5.4 Exact Phase 03 Output & Error Format (Rubric-Critical)
- **Error Message Formats (matching PDF Page 4):**
  - Type mismatch: `Semantic Error: Type mismatch at line <L>, column <C>. Variable '<name>' is declared as <T1>, but a <T2> value was provided.`
  - Undeclared identifier: `Semantic Error: Undeclared variable '<name>' at line <L>, column <C>.`
  - Redeclaration: `Semantic Error: Variable '<name>' is already declared in this scope at line <L>, column <C> (first declared at line <L0>).`
  - (Use matching clear phrasing for undeclared method, wrong arg count/type, non-boolean condition, invalid return, missing return path, missing `main`, invalid array index, etc., always starting with `Semantic Error: ... at line <L>, column <C>...`.)
- **Success Output (when no lexical, syntax, or semantic errors exist):**
  1. `Semantic Analysis Successful. Program is valid.`
  2. **Symbol Table Dump** — every archived scope (global, class, method, block), listing each entry's `Name`, `Kind`, `Type` (plus `Params`/`Returns` for methods), `Scope`, and `Line:Col`.
  3. **Annotated Parse Tree** — the exact Phase 02 Parse Tree with `[type=<T>]` on every expression/literal/identifier node and `[ref=<scope:name@line:col>]` on every used identifier and called method.

---

## 6. Project Status, Team Plan & Workload Division

### Workload Balance (5 Members)
- **Heavy Lifters (Core Compiler Engineering — Equal Load, 2 Core Tasks Each):** **Karim Bassem**, **Mahmoud Farag**, **Ali Essam**
- **Supporting Track (Formatters, CLI, Test Suites, QA & Reports — Lighter Load):** **Ahmed Shalaby**, **Omar Walid**

### Phase 01 (Completed)
| Task | Module | Owner | Status | Summary |
| :--- | :--- | :--- | :--- | :--- |
| **P1-1..9** | Lexical Analyzer, Symbol Table, CLI, Verification, Report | Full Team | **DONE** | Complete Phase 01 scanner (`src/lexer.py`, `src/cursor.py`, `src/scanners.py`, `src/scanner_delimiters.py`, `src/symbol_table.py`, `src/formatter.py`, `src/main.py`), 16/16 golden tests passing, `report.pdf`. |

### Phase 02 — Syntax Analyzer (Due Dec 20, 2026)
| Task | Owner | Load | Status | Files Owned | Deliverables & Exact Scope |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **P2-1** | **Karim Bassem** | Heavy | **DONE** (recovery always moves forward: extra `}`, code before the first class, statement in class body, bad params) | `src/parse_tree.py`, `src/errors.py`, `src/parser.py`, `tests/test_p2_core.py` | Frozen `ParseNode`, `LeafNode`, `ParseError`, `SemanticError`. Core `Parser` class (token helpers `peek`, `peek_next`, `advance`, `match`, `expect`, `error`, panic-mode `synchronize`), `Program`, `ClassDecl`, `MemberList`, `Member`, `Modifiers`, `Type` (with `[]`), `FieldDecl`, `MethodDecl`, `MethodName`, `ReturnType`, `ParamList`, and top-level `parse(source)` API. |
| **P2-2** | **Mahmoud Farag** | Heavy | **DONE** | `src/parser_statements.py`, `tests/test_p2_statements.py` | Statements & Control Flow parser (`Block`, `StmtList`, `Statement`, `VarDecl`, `AssignStmt` incl. `arr[i] = expr`, `ExprStmt`, `ReturnStmt`, `IfStmt` with dangling-else resolution, `WhileStmt`, `ForStmt` with `ForInit`/`ForUpdate`). Statement-level panic-mode recovery so multiple syntax errors are caught in one run. |
| **P2-3** | **Ali Essam** | Heavy | **DONE** | `src/parser_expressions.py`, `tests/test_p2_expressions.py` | Full left-recursion-free `Expression` parser: `Comparison` (`LOGOP`), `Additive` (`+`, `-`), `Multiplicative` (`*`, `/`), `Unary` (`+`, `-`), `Postfix` (method calls, `.` member access, `a[i]` indexing), `ArgList`, `Primary` (`NUMBER`, `STRING`, `BOOLEAN("true"/"false")`, `IDENTIFIER`, `(expr)`). Verified `TokenType.BOOLEAN` lexeme check, precedence/associativity, chained postfix suffixes, and delimiter-safe recovery. |
| **P2-4** | **Ahmed Shalaby** | Light | **DONE** | `src/parse_formatter.py`, `src/main.py`, `tests/test_p2_formatter.py` | `format_parse_tree(root)` (clean indented derivation tree) and `format_parse_output(tree, lex_errors, parse_errors)` (`Syntax Analysis Successful.` or errors). Added `--phase lex\|parse\|semantic` to `src/main.py` while keeping `python -m src <file>` backwards-compatible with Phase 01 tests. |
| **P2-5** | **Omar Walid** | Light | **DONE** (15/15 golden programs incl. invalid assignment targets, missing conditions, extra `}`; `report_phase2.pdf` 2 A4 pages; zip via `git archive`) | `tests/phase2_programs.txt`, `tests/verify_phase2.py`, `tests/expected_phase2/`, `docs/report_phase2.html`, `report_phase2.pdf` | Comprehensive valid + syntax-error Mini Java test suite (including PDF sample, missing `;`, missing `)`/`}`, dangling-else, multi-error recovery, lexical+syntax errors). 1–2 page Phase 02 Brief Report (EBNF grammar, Recursive Descent justification, Parse Tree class hierarchy, error detection & recovery) + `phase02-submission.zip`. |

### Phase 03 — Semantic Analyzer (Due Dec 20, 2026)
| Task | Owner | Load | Status | Files Owned | Deliverables & Exact Scope |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **P3-1** | **Karim Bassem** | Heavy | **DONE** (scope archiving, field-shadowing vs same-method redeclaration, method overloading, `public static void main` variants, Pass 1/2 hooks) | `src/scoped_symbol_table.py`, `src/semantic_analyzer.py`, `tests/test_p3_scopes.py` | `SemanticSymbol`, `Scope`, `ScopedSymbolTable` (hierarchical scopes, scope archiving in `all_scopes` for full dump, field-shadowing allowed / same-method redeclaration blocked, method signatures). `SemanticAnalyzer` class & Pass 1 (register classes/fields/methods, verify `public static void main` exists, drive scope enter/exit and orchestrate Passes 1 & 2). |
| **P3-2** | **Mahmoud Farag** | Heavy | **DONE** (literals incl. char escapes & empty/multi-char errors, `MATHOP` + `+` String concat, `LOGOP`, unary `+/-`, array indexing & `.length`, overloaded/cross-class method calls, `ERROR_TYPE` non-cascading propagation, `inferred_type`/`symbol_ref` annotations) | `src/semantic_types.py`, `tests/test_p3_types.py` | Expression type checker & annotator: literal typing (`int`, `float`, `String`, single-char `'c'` with escapes, `boolean`), `is_assignable` (`int → float`), `MATHOP` + **`+` String concatenation**, `LOGOP`, unary `+/-`, array indexing (`int` index on `T[]`), method call arg count/type matching, `ERROR_TYPE` propagation (no cascading errors), writing `inferred_type` + `symbol_ref` onto every expression/leaf node. |
| **P3-3** | **Ali Essam** | Heavy | **DONE** (`VarDecl`/`AssignStmt` incl. `arr[i]`, `boolean` conditions, isolated `for`-scope, `void` vs non-`void` `ReturnStmt`, definite-return path analysis, `analyze()` integration) | `src/semantic_statements.py`, `tests/test_p3_statements.py` | Statement semantic checker: `VarDecl` & `AssignStmt` (including `arr[i] = expr`) compatibility, `if`/`while`/`for` `boolean` condition checks, `for`-loop isolated scope, `ReturnStmt` checks (`void` vs non-`void`), **definite-return control-flow analysis** (every non-`void` method must return on all paths), and end-to-end `analyze(source)` integration test. |
| **P3-4** | **Ahmed Shalaby** | Light | **DONE** (all archived scopes incl. popped/empty blocks, method params/returns, `[type=...]`/`[ref=...]` annotations, lex→parse→semantic error ordering, CLI `--phase semantic` + `-o` + `--strict`) | `src/semantic_formatter.py`, `src/main.py`, `tests/test_p3_formatter.py` | `format_scoped_symbol_table(table)` (dumps EVERY archived scope: class, method, block with name, kind, type, params/returns, scope, line:col), `format_annotated_tree(root)` (Parse Tree with `[type=...]` and `[ref=...]`), `format_semantic_output(...)` (`Semantic Analysis Successful. Program is valid.` or errors). Wire `--phase semantic` in `src/main.py`. |
| **P3-5** | **Omar Walid** | Light | **DONE** (16/16 golden programs incl. spec Page 4 sample, duplicate method signature, scope leaks, redeclarations, widening/narrowing, `+` concat, return paths, arrays & calls; `report_phase3.pdf` 1 A4 page) | `tests/phase3_programs.txt`, `tests/verify_phase3.py`, `tests/expected_phase3/`, `docs/report_phase3.html`, `report_phase3.pdf` | Test suite covering valid programs + every semantic rule (exact PDF Page 4 sample, undeclared, `for`-scope leak, redeclaration, field shadowing, missing `main`, widening/narrowing, `+` string concat, non-boolean condition, return type & missing return path, bad method args, bad array index). 1–2 page Phase 03 Brief Report (Symbol Table design, Semantic Rules incl. `+` concat, Error Detection & examples) + `phase03-submission.zip`. |

### Recommended Execution Order (Dependencies)
1. **Start immediately:** `P2-1` (Karim) creates the frozen files (`src/parse_tree.py`, `src/errors.py`, `src/parser.py`).
2. **Parallel Wave 1 (Phase 02):** Once `P2-1` is merged, `P2-2` (Mahmoud), `P2-3` (Ali), and `P2-4` (Ahmed) run completely in parallel, followed by `P2-5` (Omar) QA + Report.
3. **Parallel Wave 2 (Phase 03):** `P3-1` (Karim) creates `src/scoped_symbol_table.py` and `src/semantic_analyzer.py` skeleton (can even start in parallel with `P2-5`!). Then `P3-2` (Mahmoud), `P3-3` (Ali), and `P3-4` (Ahmed) run completely in parallel, followed by `P3-5` (Omar) QA + Report.

---

## 7. How to Run & Verify

Use `python` on Windows (`python3` on macOS/Linux).

```bash
# Phase 01 (Lexer — must ALWAYS stay green!)
python -m src path/to/program.java
python -m src --phase lex path/to/program.java
python tests/verify.py

# Phase 02 (Parser)
python -m src --phase parse path/to/program.java
python -X utf8 tests/test_p2_core.py
python -X utf8 tests/test_p2_statements.py
python -X utf8 tests/test_p2_expressions.py
python -X utf8 tests/test_p2_formatter.py
python -X utf8 tests/verify_phase2.py

# Phase 03 (Semantic Analyzer)
python -m src --phase semantic path/to/program.java
python -X utf8 tests/test_p3_scopes.py
python -X utf8 tests/test_p3_types.py
python -X utf8 tests/test_p3_statements.py
python -X utf8 tests/test_p3_formatter.py
python -X utf8 tests/verify_phase3.py

# Quick syntax check across all modules
python -m py_compile src/*.py

# Build Reports (LibreOffice — must stay 1–2 A4 pages each)
soffice --headless --convert-to pdf:writer_web_pdf_Export --outdir . docs/report_phase2.html
soffice --headless --convert-to pdf:writer_web_pdf_Export --outdir . docs/report_phase3.html

# Build Submission Zips from committed files
git archive --format=zip --prefix=phase02-submission/ -o phase02-submission.zip HEAD src tests README.md report_phase2.pdf
git archive --format=zip --prefix=phase03-submission/ -o phase03-submission.zip HEAD src tests README.md report_phase3.pdf
```

---

## 8. Gotchas & Lessons Learned

- **No pytest:** All tests are plain Python scripts using `assert` + `print` (initialize `sys.path` if needed so they run directly).
- **Windows console:** Use `-X utf8` so checkmark/Unicode prints do not raise `UnicodeEncodeError`.
- **`TokenType.BOOLEAN` trap:** `"boolean"`, `"true"`, and `"false"` all share `TokenType.BOOLEAN`. Always check `token.lexeme` to distinguish the type keyword from boolean literals.
- **Python `SyntaxError` shadowing:** Our syntax error dataclass is named `ParseError` in `src/errors.py` so it never shadows Python's built-in `SyntaxError`, while its formatted message starts with `"Syntax Error: ..."`.
- **Recovery must always move forward:** `synchronize()` does not consume `}` or starter keywords, so a loop that reports an error on one of those tokens must `advance()` past it first, or the parser hangs.
- **Archive popped scopes:** Phase 03 requires dumping **every** scope (class, method, and block scopes) at the end of analysis. `exit_scope()` must pop `current` back to `parent` without deleting the scope from `all_scopes`.
- **Prevent cascading semantic errors:** Assign `ERROR_TYPE = "<error>"` to any failed expression and treat `ERROR_TYPE` as compatible with all operators/assignments so one undeclared variable doesn't trigger 5 follow-up type errors.
- **Concrete Parse Tree vs AST:** Phase 02 & Phase 03 rubrics explicitly require a **Parse Tree** showing grammar derivations (`Program → ClassDecl → ...`), not a stripped AST. `ParseNode` satisfies both Phase 02 printing and Phase 03 annotation cleanly.
- **Report must match code:** Document `+` String concatenation and the exact operator set in `report_phase3.pdf`, verify page count (`pdfinfo report_phase2.pdf`, `pdfinfo report_phase3.pdf` → 1–2 pages), and commit PDFs before running `git archive`.
