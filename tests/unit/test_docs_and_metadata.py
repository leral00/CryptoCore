import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src" / "cryptocore"
API = (ROOT / "docs" / "API.md").read_text(encoding="utf-8")


def _source_files():
    return sorted(p for p in SRC.rglob("*.py") if "__pycache__" not in p.parts)


# Структура репозитория

@pytest.mark.parametrize("path", [
    "docs/API.md", "docs/USERGUIDE.md", "docs/DEVELOPMENT.md", "docs/examples",
    "CHANGELOG.md", "CONTRIBUTING.md", "SECURITY.md", "README.md",
    "tests/unit", "tests/integration", "tests/vectors", "tests/run_tests.py",
    "requirements.txt", "requirements-lock.txt", "pyproject.toml",
])
def test_required_files_exist(path):
    assert (ROOT / path).exists(), f"{path} отсутствует"


def test_test_files_have_unique_names():
    names = [p.name for p in (ROOT / "tests").rglob("test_*.py")]
    assert len(names) == len(set(names)), "имена файлов тестов должны быть уникальны"


# Docstring (STR-4)

def _missing_docstrings():
    missing = []
    for path in _source_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        rel = path.relative_to(ROOT)
        if not ast.get_docstring(tree):
            missing.append(f"{rel}: модуль")
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                dunder = node.name.startswith("__") and node.name != "__init__"
                if not dunder and not ast.get_docstring(node):
                    missing.append(f"{rel}:{node.lineno} {node.name}")
    return missing


def test_every_module_function_and_class_has_docstring():
    assert _missing_docstrings() == []


# API.md (DOC-1, DOC-3)

def _public_names():
    names = set()
    for path in _source_files():
        if path.name.startswith("_") and path.name != "__init__.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and not node.name.startswith("_"):
                names.add(node.name)
    return names


def test_api_md_mentions_every_public_function_and_class():
    # низкоуровневые внутренности хеш-классов документируются на уровне таблицы методов
    internal = {"keccak_f1600", "BlockHash", "SHA256", "SHA3_256"}
    missing = sorted(n for n in _public_names() - internal if n not in API)
    assert missing == []
    for name in internal:
        assert name in API


@pytest.mark.parametrize("module", [
    "cryptocore.aes", "cryptocore.modes", "cryptocore.hash", "cryptocore.mac",
    "cryptocore.kdf", "cryptocore.csprng",
])
def test_api_md_has_section_for_each_required_module(module):
    assert f"## Модуль `{module}`" in API


def test_api_md_documents_required_parts():
    for part in ("**Параметры", "**Возвращает", "**Исключения", "**Пример", "**Безопасность",
                 "mermaid", "Версия и совместимость"):
        assert part in API


def test_importable_public_modules_exist():
    import importlib

    for name in ("aes", "modes", "hash", "mac", "kdf", "csprng", "aead", "file_io"):
        importlib.import_module(f"cryptocore.{name}")


# Версия (DOC-5)

def _pyproject_version():
    match = re.search(r'^version\s*=\s*"([^"]+)"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"), re.M)
    return match.group(1)


def test_version_is_consistent_everywhere():
    import cryptocore

    version = _pyproject_version()
    assert cryptocore.__version__ == version
    assert re.search(rf"^## \[{re.escape(version)}\]", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
    assert version in API


# Безопасность (QA-1)

def test_no_hardcoded_keys_in_source():
    pattern = re.compile(r"""["'][0-9a-fA-F]{32,}["']""")
    offenders = []
    for path in _source_files():
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if pattern.search(line) and "Example" not in line and ">>>" not in line:
                offenders.append(f"{path.relative_to(ROOT)}:{number}")
    assert offenders == []


def test_source_does_not_use_insecure_random_or_dangerous_calls():
    banned = re.compile(r"^\s*(import random|from random import)|\bpickle\b|os\.system\(|shell=True|\beval\(",
                        re.M)
    offenders = [str(p.relative_to(ROOT)) for p in _source_files()
                 if banned.search(p.read_text(encoding="utf-8"))]
    assert offenders == []


def test_library_code_does_not_print():
    cli = {"cli_parser.py", "dgst_cli.py", "derive_cli.py"}
    offenders = []
    for path in _source_files():
        if path.name in cli:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "print":
                offenders.append(f"{path.relative_to(ROOT)}:{node.lineno}")
    assert offenders == []


def test_secure_random_is_used_for_key_material():
    text = (SRC / "csprng.py").read_text(encoding="utf-8")
    assert "os.urandom" in text


# Зависимости (QA-3)

def test_lock_file_pins_exact_versions():
    lines = [l.strip() for l in (ROOT / "requirements-lock.txt").read_text(encoding="utf-8").splitlines()
             if l.strip() and not l.startswith("#")]
    assert lines
    for line in lines:
        assert re.fullmatch(r"[A-Za-z0-9_.\-]+==\d+(\.\d+)*", line), line

    names = {l.split("==")[0].lower() for l in lines}
    assert "pycryptodome" in names


def test_runtime_dependency_declared_in_pyproject_and_requirements():
    assert "pycryptodome" in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "pycryptodome" in (ROOT / "requirements.txt").read_text(encoding="utf-8")


def test_only_aes_module_imports_pycryptodome():
    offenders = []
    for path in _source_files():
        if path.name == "aes.py":
            continue
        if re.search(r"^\s*(from|import)\s+Crypto\b", path.read_text(encoding="utf-8"), re.M):
            offenders.append(str(path.relative_to(ROOT)))
    assert offenders == []
