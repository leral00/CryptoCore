import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

from cli_helpers import run_cryptocore, text

ROOT = Path(__file__).resolve().parents[2]
LARGE = os.environ.get("CRYPTOCORE_LARGE_TESTS") == "1"


def _make_file(path, size_mb):
    block = bytes((i * 11) % 256 for i in range(1024 * 1024))
    reference = hashlib.sha256()
    with open(path, "wb") as file:
        for _ in range(size_mb):
            file.write(block)
            reference.update(block)
    return reference.hexdigest()


def test_medium_file_hash_via_cli(tmp_path):
    path = tmp_path / "medium.bin"
    expected = _make_file(path, 4)

    result = run_cryptocore("dgst", "--algorithm", "sha256", "--input", str(path))

    assert result.returncode == 0, text(result.stderr)
    assert text(result.stdout).split()[0] == expected


def test_medium_file_encrypt_decrypt_roundtrip(tmp_path):
    path = tmp_path / "medium.bin"
    _make_file(path, 2)
    enc, dec = tmp_path / "m.enc", tmp_path / "m.dec"
    key = "00112233445566778899aabbccddeeff"

    for mode in ("ctr", "gcm"):
        args = ["--algorithm", "aes", "--mode", mode]
        assert run_cryptocore(*args, "--encrypt", "--key", key, "--input", str(path),
                              "--output", str(enc)).returncode == 0
        assert run_cryptocore(*args, "--decrypt", "--key", key, "--input", str(enc),
                              "--output", str(dec)).returncode == 0
        assert dec.read_bytes() == path.read_bytes()


@pytest.mark.skipif(not LARGE, reason="задайте CRYPTOCORE_LARGE_TESTS=1 (файл > 1 ГБ, очень долго)")
def test_file_larger_than_1gb_is_hashed_correctly():
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "large_file_test.py"), "--size-mb", "1100"],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
