import difflib
import sys
from pathlib import Path

# Add project root to sys.path so it runs directly or with -m
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.parse_formatter import format_parse_output
from src.parser import parse
from tests.verify import split_cases  # same "### TEST NN: label" format as Phase 01

PROGRAMS = ROOT / "tests" / "phase2_programs.txt"
EXPECTED_DIR = ROOT / "tests" / "expected_phase2"


def run_case(program: str) -> str:
    tree, lex_errors, parse_errors = parse(program)
    return format_parse_output(tree, lex_errors, parse_errors)


def main() -> int:
    # --write-missing creates expected files for new cases (review them by hand!)
    write_missing = "--write-missing" in sys.argv
    cases = split_cases(PROGRAMS.read_text(encoding="utf-8"))
    failed = 0

    for number, label, program in cases:
        actual = run_case(program)
        expected_file = EXPECTED_DIR / f"test_{number}.out"

        if not expected_file.exists():
            if write_missing:
                EXPECTED_DIR.mkdir(exist_ok=True)
                expected_file.write_text(actual, encoding="utf-8")
                print(f"NEW  TEST {number}: {label} -> wrote {expected_file.name}")
            else:
                failed += 1
                print(f"FAIL TEST {number}: {label} (missing {expected_file.name})")
            continue

        expected = expected_file.read_text(encoding="utf-8").rstrip()
        if expected == actual.rstrip():
            print(f"PASS TEST {number}: {label}")
        else:
            failed += 1
            print(f"FAIL TEST {number}: {label}")
            diff = difflib.unified_diff(
                expected.splitlines(), actual.rstrip().splitlines(),
                "expected", "actual", lineterm="",
            )
            print("\n".join(diff))

    print(f"\n{len(cases) - failed}/{len(cases)} tests passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
