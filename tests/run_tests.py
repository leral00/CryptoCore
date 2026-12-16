import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
SUITES = ("unit", "integration", "vectors", "performance")


def run_all_tests(argv=None) -> bool:
    argv = list(sys.argv[1:] if argv is None else argv)

    try:
        import pytest
    except ImportError:
        print("pytest не найден. Установите зависимости: pip install -r requirements-dev.txt")
        return False

    if argv and argv[0] in SUITES:
        targets = [str(TESTS / argv.pop(0))]
    else:
        targets = [str(TESTS / name) for name in SUITES]

    return pytest.main(["-q", *targets, *argv]) == 0


if __name__ == "__main__":
    sys.exit(0 if run_all_tests() else 1)
