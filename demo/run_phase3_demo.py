import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO_FILES = [
    ("Valid Program (edit demo/phase3_valid.java to test changes)", ROOT / "demo" / "phase3_valid.java"),
    ("Semantic Errors - Spec Page 4 (edit demo/phase3_error.java to test changes)", ROOT / "demo" / "phase3_error.java"),
]


def run_semantic(path: Path) -> None:
    res = subprocess.run(
        [sys.executable, "-m", "src", "--phase", "semantic", str(path)],
        cwd=ROOT,
        text=True,
    )
    if res.returncode != 0:
        sys.exit(res.returncode)


def main() -> None:
    # If the user passes a custom file, run only that file
    if len(sys.argv) > 1:
        run_semantic(Path(sys.argv[1]).resolve())
        return

    for title, path in DEMO_FILES:
        print("=" * 60)
        print(f"PHASE 03 DEMO: {title}")
        print("=" * 60)
        print(path.read_text(encoding="utf-8"))
        print("-" * 60)
        run_semantic(path)

    print("=" * 60)
    print("RUNNING ALL PHASE 03 GOLDEN TESTS")
    print("=" * 60)
    subprocess.run([sys.executable, str(ROOT / "tests" / "verify_phase3.py")], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
