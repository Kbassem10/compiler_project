import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO_FILES = [
    ("Valid Program (edit demo/phase2_valid.java to test changes)", ROOT / "demo" / "phase2_valid.java"),
    ("Syntax Error Program (edit demo/phase2_error.java to test changes)", ROOT / "demo" / "phase2_error.java"),
]


def run_parse(path: Path) -> None:
    res = subprocess.run(
        [sys.executable, "-m", "src", "--phase", "parse", str(path)],
        cwd=ROOT,
        text=True,
    )
    if res.returncode != 0:
        sys.exit(res.returncode)


def main() -> None:
    # If the user passes a custom file, run only that file
    if len(sys.argv) > 1:
        run_parse(Path(sys.argv[1]).resolve())
        return

    for title, path in DEMO_FILES:
        print("=" * 60)
        print(f"PHASE 02 DEMO: {title}")
        print("=" * 60)
        print(path.read_text(encoding="utf-8"))
        print("-" * 60)
        run_parse(path)

    print("=" * 60)
    print("RUNNING ALL PHASE 02 GOLDEN TESTS")
    print("=" * 60)
    subprocess.run([sys.executable, str(ROOT / "tests" / "verify_phase2.py")], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
