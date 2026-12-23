# Mini Java Compiler (Phases 01–03)

CSCI415 - Compiler Design project. A complete Mini Java compiler front-end built from scratch in Python (Standard Library only):
- **Phase 01 (Done):** Lexical Analysis (Scanner + Symbol Table)
- **Phase 02 (DONE):** Syntax Analysis (Recursive Descent Parser + Parse Tree + Panic-Mode Recovery)
- **Phase 03 (DONE):** Semantic Analysis (Scoped Symbol Table + Type/Scope/Return Checks + Annotated Parse Tree)

---

## Project Structure

```
compiler_project/
├── src/
│   ├── token_type.py   # Enum of all 31 token types
│   ├── token.py        # Token class (type, lexeme, line, column)
│   ├── errors.py       # LexicalError, ParseError, SemanticError classes
│   ├── parse_tree.py   # ParseNode & LeafNode (Phase 02/03 tree)
│   ├── parser.py       # P2-1 core recursive descent parser & parse(source)
│   ├── parser_statements.py  # P2-2 statements & control flow parser
│   ├── parser_expressions.py # P2-3 expression parser (precedence, calls, arrays)
│   ├── parse_formatter.py    # P2-4 parse tree & syntax output formatter
│   ├── scoped_symbol_table.py # P3-1 hierarchical scoped symbol table & type helpers
│   ├── semantic_analyzer.py   # P3-1 Pass 1 registration, main check & Pass 2 orchestrator
│   ├── semantic_types.py      # P3-2 expression type checker, + String concat & tree annotator
│   ├── semantic_statements.py # P3-3 statement semantics & definite-return analysis
│   ├── semantic_formatter.py  # P3-4 symbol table dump & annotated parse tree formatter
│   ├── cursor.py       # SourceCursor interface & FileCursor / StringCursor
│   ├── conventions.py  # Keywords, operators, and delimiters maps
│   ├── scanners.py     # Task 3 word, number & string sub-scanners
│   ├── scanner_delimiters.py # Task 4 operators, delimiters & illegal chars
│   ├── symbol_table.py # Task 5 hash-table symbol table (chaining)
│   ├── lexer.py        # Main scanning loop: tokenize(source)
│   ├── formatter.py    # Task 6 output formatter (tokens, errors, symbol table)
│   ├── main.py         # Task 6 CLI entry point
│   └── __main__.py     # Lets the package run with `python -m src`
├── tests/
│   ├── test_programs.txt # Labelled test programs (### TEST NN: label)
│   ├── expected/         # Expected output for each test (test_NN.out)
│   ├── verify.py         # Runs every test program and diffs against expected/
│   ├── test_task2.py     # Task 2 cursor & comments test suite
│   ├── test_task3.py     # Task 3 scanners test suite
│   ├── test_task4.py     # Task 4 operators & delimiters test suite
│   ├── test_task5.py     # Task 5 symbol table test suite
│   ├── test_task6.py     # Task 6 CLI & formatter test suite
│   ├── test_task7.py     # Task 7 lexer pipeline integration test suite
│   ├── test_p2_core.py   # P2-1 core parser test suite
│   ├── test_p2_statements.py  # P2-2 statement parser test suite
│   ├── test_p2_expressions.py # P2-3 expression parser test suite
│   ├── test_p2_formatter.py   # P2-4 parse formatter & CLI test suite
│   ├── test_p3_scopes.py      # P3-1 scoped symbol table & Pass 1 test suite
│   ├── test_p3_types.py       # P3-2 expression type checker & annotator test suite
│   ├── test_p3_statements.py  # P3-3 statement semantics & return-path test suite
│   ├── test_p3_formatter.py   # P3-4 semantic formatter & CLI test suite
│   ├── phase2_programs.txt    # P2-5 Phase 02 golden test programs
│   ├── expected_phase2/       # P2-5 expected Phase 02 outputs
│   ├── verify_phase2.py       # P2-5 Phase 02 golden verifier
│   ├── phase3_programs.txt    # P3-5 Phase 03 golden test programs
│   ├── expected_phase3/       # P3-5 expected Phase 03 outputs
│   └── verify_phase3.py       # P3-5 Phase 03 golden verifier
├── report.pdf          # Phase 01 report (2 pages)
├── report_phase2.pdf   # Phase 02 report (2 pages)
├── report_phase3.pdf   # Phase 03 report (1 page)
├── README.md
├── docs/               # Notes + report source (repo only, not in the submission zip)
└── AGENTS.md           # Developer/agent guide (repo only)
```

---

## Prerequisites

- Python 3.10 or newer. Nothing else: no packages to install, only the standard library.
- On Windows the command is `python`; on macOS/Linux use `python3` in every command below.
- Run every command from the project folder (the one that contains `src/` and `tests/`).

## Build

There is no build step (Python runs the source directly). Optional syntax check:

```bash
python -m compileall -q src
```

## How to Run

```bash
# Scan, parse, or semantically analyze a Mini Java file
python -m src path/to/program.java
python -m src --phase parse path/to/program.java
python -m src --phase semantic path/to/program.java
python -m src program.java -o result.txt   # save the output to a file
python -m src program.java --strict        # exit code 1 if any error was found

# Run tests (-X utf8 is needed on Windows consoles)
python -X utf8 tests/test_task2.py
python -X utf8 tests/test_task3.py
python -X utf8 tests/test_task4.py
python -X utf8 tests/test_task5.py
python -X utf8 tests/test_task6.py
python -X utf8 tests/test_task7.py
python -X utf8 tests/test_p2_core.py
python -X utf8 tests/test_p2_statements.py
python -X utf8 tests/test_p2_expressions.py
python -X utf8 tests/test_p2_formatter.py
python -X utf8 tests/test_p3_scopes.py
python -X utf8 tests/test_p3_types.py
python -X utf8 tests/test_p3_statements.py
python -X utf8 tests/test_p3_formatter.py

# Check golden programs against expected outputs (Phases 01, 02, 03)
python tests/verify.py
python -X utf8 tests/verify_phase2.py
python -X utf8 tests/verify_phase3.py
```

Example output:

```
Lexeme: int, Token: INT
Lexeme: x, Token: IDENTIFIER
Lexeme: =, Token: ASSIGN
Lexeme: 10, Token: NUMBER
Error: invalid character '@' at line 1, column 12.
Lexeme: 5, Token: NUMBER
Lexeme: ;, Token: SEMICOLON
Lexeme: EOF, Token: EOF

Symbol Table
Index: 0, Name: x, Occurrences: 1:5
```

---

## Submission

Commit everything first: the zips contain only committed files, so no caches or local files get in.

```bash
# Phase 01 (commit 9b4613b is the final Phase 01 version, before Phases 02 and 03 were added)
git archive --format=zip --prefix=phase01-submission/ -o phase01-submission.zip 9b4613b src tests README.md report.pdf

# Phase 02
git archive --format=zip --prefix=phase02-submission/ -o phase02-submission.zip HEAD src tests README.md report_phase2.pdf

# Phase 03
git archive --format=zip --prefix=phase03-submission/ -o phase03-submission.zip HEAD src tests README.md report_phase3.pdf
```

---

## Core Contracts (Frozen)

### 1. `TokenType` (31 Members)
- **Class keywords:** `CLASS`, `PUBLIC`, `STATIC`, `VOID`, `MAIN`
- **Type keywords:** `INT`, `FLOAT`, `BOOLEAN`, `CHAR`, `STRING_TYPE`
- **Control keywords:** `IF`, `ELSE`, `WHILE`, `FOR`, `RETURN`
- **Literals & names:** `IDENTIFIER`, `NUMBER`, `STRING`
- **Operators:** `ASSIGN` (`=`), `MATHOP` (`+`, `-`, `*`, `/`), `LOGOP` (`==`, `!=`, `<`, `>`, `<=`, `>=`)
- **Delimiters:** `LPAR`, `RPAR`, `LCUR`, `RCUR`, `LSQU`, `RSQU`, `SEMICOLON`, `COMMA`, `DOT`
- **Control:** `EOF`

### 2. `Token`
Immutable token object containing:
- `type`: `TokenType`
- `lexeme`: exact raw string from source
- `line`: 1-indexed line of the first character
- `column`: 1-indexed column of the first character

### 3. `LexicalError`
Immutable error diagnostic containing:
- `message`: error description string
- `line`: 1-indexed line of offending character
- `column`: 1-indexed column of offending character

### 4. `SourceCursor`
Abstract interface to traverse the source code character by character:
- `peek()`: look at current char (returns `'\0'` at EOF)
- `peekNext()`: look at next char (returns `'\0'` at EOF)
- `advance()`: consume and return current char
- `isAtEnd()`: returns boolean
- `getLine()`: current 1-indexed line
- `getColumn()`: current 1-indexed column

---

## Branch & Collaboration Rules

- `main` branch is protected.
- Each teammate works on their branch: `task-N-short-name` (e.g. `task-2-cursor`).
- Pull requests need at least 1 teammate review before merge.

---

## Team Members

- **Karim Bassem** (ID: `231000797`)
- **Omar Walid Khalafallah** (ID: `231000554`)
- **Ahmed Khaled Shalaby** (ID: `231000514`)
- **Mahmoud Farag** (ID: `231002115`)
- **Ali Essam Ali** (ID: `231001040`)

---

## Task Roadmap & To-Do Checklist (For Humans & AI Agents)

> **Status Sync Rule:** Whenever a task is finished and tested, **both humans and AI agents MUST mark its checkbox `- [ ]` → `- [x]` below AND flip its status from `TODO` to `DONE` in `AGENTS.md` (Section 6).**
> Tasks are sorted in strict dependency order. Tasks inside the same **Parallel Wave** touch different files and can be implemented **at the same time** with zero merge conflicts.

### Phase 01 — Lexical Analysis (Completed)
- [x] **P1-1:** Setup & Frozen Contracts — **Karim Bassem**
- [x] **P1-2:** Cursor & Comments Engine — **Karim Bassem**
- [x] **P1-3:** Words, Numbers & Strings Scanners — **Mahmoud Farag**
- [x] **P1-4:** Delimiters & Operators Scanner — **Ali Essam**
- [x] **P1-5:** Hash-Table Symbol Table — **Ahmed Shalaby**
- [x] **P1-6:** CLI Driver & Output Formatter — **Omar Walid**
- [x] **P1-7:** Lexer Pipeline Integration — **Karim Bassem**
- [x] **P1-8:** Verification & QA — **Mahmoud Farag**
- [x] **P1-9:** Phase 01 Report & Submission — **Omar Walid**

---

### Phase 02 — Syntax Analysis (Due Dec 20, 2026)

#### Wave 1 — Must Be Done First (Unblocks All Phase 02 Tasks)
- [x] **P2-1:** Frozen Parse Tree / Error Contracts & Core Parser Engine — **Karim Bassem** *(Depends on: Phase 01)*
  - Files: `src/parse_tree.py`, `src/errors.py`, `src/parser.py`, `tests/test_p2_core.py`
  - Scope: `ParseNode`, `LeafNode`, `ParseError`, `SemanticError`, base `Parser` + `synchronize()`, `Program`, `ClassDecl`, `Member`, `FieldDecl`, `MethodDecl`, `Type`, `ParamList`, `parse(source)`.

#### Wave 2 — Can Run in Parallel (Start Immediately After `P2-1` Merges)
- [x] **P2-2:** Statements & Control Flow Parser + Recovery — **Mahmoud Farag** *(Depends on: `P2-1` | Parallel with `P2-3`, `P2-4`)*
  - Files: `src/parser_statements.py`, `tests/test_p2_statements.py`
  - Scope: `Block`, `StmtList`, `Statement`, `VarDecl`, `AssignStmt` (`x = e`, `a[i] = e`), `ExprStmt`, `ReturnStmt`, `IfStmt` (dangling-else), `WhileStmt`, `ForStmt` (`ForInit`/`ForUpdate`), statement-level panic-mode recovery.
- [x] **P2-3:** Expression Parser (Precedence, Calls & Arrays) — **Ali Essam** *(Depends on: `P2-1` | Parallel with `P2-2`, `P2-4`)*
  - Files: `src/parser_expressions.py`, `tests/test_p2_expressions.py`
  - Scope: Left-recursion-free `Comparison` (`LOGOP`), `Additive` (`+`/`-`), `Multiplicative` (`*`/`/`), `Unary` (`+`/`-`), `Postfix` (calls, `.` member, `a[i]`), `ArgList`, `Primary` (incl. `boolean` vs `true`/`false` lexeme check).
- [x] **P2-4:** Parse Tree Formatter & CLI `--phase` Mode — **Ahmed Shalaby** *(Depends on: `P2-1` | Parallel with `P2-2`, `P2-3`)*
  - Files: `src/parse_formatter.py`, `src/main.py`, `tests/test_p2_formatter.py`
  - Scope: `format_parse_tree()`, `format_parse_output()` (`Syntax Analysis Successful.` or errors), add `--phase lex|parse|semantic` to `src/main.py` without breaking Phase 01 tests.

#### Wave 3 — Phase 02 QA, Report & Submission (Start Drafting Anytime; Final Run After `P2-2`, `P2-3`, `P2-4`)
- [x] **P2-5:** Phase 02 Test Programs, Verification & Brief Report — **Omar Walid** *(Depends on: `P2-2`, `P2-3`, `P2-4` | Can run in parallel with `P3-1`)*
  - Files: `tests/phase2_programs.txt`, `tests/verify_phase2.py`, `tests/expected_phase2/`, `docs/report_phase2.html`, `report_phase2.pdf`
  - Done: 15/15 golden programs (`python -X utf8 tests/verify_phase2.py`), `report_phase2.pdf` (2 A4 pages), `phase02-submission.zip` built from `main` with `git archive`.
  - Scope: Valid + syntax-error test suite, end-to-end verification, 1–2 page Phase 02 report, and `phase02-submission.zip`.

---

### Phase 03 — Semantic Analysis (Due Dec 20, 2026)

#### Wave 4 — Must Be Done Before Other Phase 03 Tasks (Can Run in Parallel with `P2-5`)
- [x] **P3-1:** Scoped Symbol Table & Pass 1 / Orchestrator — **Karim Bassem** *(Depends on: `P2-1` | Can start right after Phase 02 parser merges)*
  - Files: `src/scoped_symbol_table.py`, `src/semantic_analyzer.py`, `tests/test_p3_scopes.py`
  - Scope: `SemanticSymbol`, `Scope`, `ScopedSymbolTable` (scope archiving in `all_scopes`, field shadowing vs same-method redeclaration, method signatures), `is_assignable()`, `ERROR_TYPE`, Pass 1 registration, `public static void main` check.

#### Wave 5 — Can Run in Parallel (Start Immediately After `P3-1` Merges)
- [x] **P3-2:** Expression Type Checker, `+` String Concat & Tree Annotator — **Mahmoud Farag** *(Depends on: `P3-1` | Parallel with `P3-3`, `P3-4`)*
  - Files: `src/semantic_types.py`, `tests/test_p3_types.py`
  - Scope: Literal typing (`int`, `float`, `String`, single-char `char`, `boolean`), `MATHOP` + `+` String concatenation, `LOGOP`, unary `+/-`, array indexing, method call arg checking, `ERROR_TYPE` propagation, annotating `inferred_type` & `symbol_ref` on nodes.
- [x] **P3-3:** Statement Semantics, Return-Path Analysis & Full Integration — **Ali Essam** *(Depends on: `P3-1` | Parallel with `P3-2`, `P3-4`)*
  - Files: `src/semantic_statements.py`, `tests/test_p3_statements.py`
  - Scope: `VarDecl`/`AssignStmt` compatibility, `boolean` conditions (`if`/`while`/`for`), isolated `for`-loop scope, `ReturnStmt` checks (`void` vs non-`void`), definite-return path analysis, full `analyze(source)` integration.
- [x] **P3-4:** Symbol Table Dump & Annotated Parse Tree Formatter — **Ahmed Shalaby** *(Depends on: `P3-1` | Parallel with `P3-2`, `P3-3`)*
  - Files: `src/semantic_formatter.py`, `src/main.py`, `tests/test_p3_formatter.py`
  - Scope: `format_scoped_symbol_table()` (all archived scopes), `format_annotated_tree()` (`[type=...]` and `[ref=...]`), `format_semantic_output()` (`Semantic Analysis Successful. Program is valid.` or errors), wire `--phase semantic`.

#### Wave 6 — Final Phase 03 QA, Report & Submission (After `P3-2`, `P3-3`, `P3-4`)
- [x] **P3-5:** Phase 03 Test Programs, Verification & Brief Report — **Omar Walid** *(Depends on: `P3-2`, `P3-3`, `P3-4`)*
  - Files: `tests/phase3_programs.txt`, `tests/verify_phase3.py`, `tests/expected_phase3/`, `docs/report_phase3.html`, `report_phase3.pdf`
  - Done: 16/16 golden programs (`python -X utf8 tests/verify_phase3.py`), `report_phase3.pdf` (1 A4 page); build `phase03-submission.zip` from committed `HEAD` with `git archive`.
  - Scope: Valid + error test suite covering every semantic rule (incl. PDF Page 4 sample), end-to-end verification, 1–2 page Phase 03 report (documenting `+` String concat), and `phase03-submission.zip`.
