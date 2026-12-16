import os
import subprocess
import sys
from pathlib import Path

import pytest

SRC = str(Path(__file__).resolve().parents[1] / "src")

KEY = "00112233445566778899aabbccddeeff"
OTHER_KEY = "ffeeddccbbaa99887766554433221100"
AAD = "aabbccddeeff"


def run_cli(*arguments):
    existing = os.environ.get("PYTHONPATH")
    env = {
        **os.environ,
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONPATH": SRC + (os.pathsep + existing if existing else ""),
    }

    return subprocess.run(
        [sys.executable, "-m", "cryptocore.cli_parser", *arguments],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )


def encrypt(tmp_path, mode="gcm", aad=AAD, data=b"Hello GCM world", key=KEY, extra=()):
    plain = tmp_path / "plain.txt"
    cipher = tmp_path / "cipher.bin"
    plain.write_bytes(data)

    args = ["--algorithm", "aes", "--mode", mode, "--encrypt", "--key", key,
            "--input", str(plain), "--output", str(cipher)]

    if aad is not None:
        args += ["--aad", aad]

    result = run_cli(*args, *extra)
    assert result.returncode == 0, result.stderr
    return cipher


def decrypt(tmp_path, cipher, mode="gcm", aad=AAD, key=KEY, name="out.txt", extra=()):
    out = tmp_path / name
    args = ["--algorithm", "aes", "--mode", mode, "--decrypt", "--key", key,
            "--input", str(cipher), "--output", str(out)]

    if aad is not None:
        args += ["--aad", aad]

    return run_cli(*args, *extra), out


@pytest.mark.parametrize("mode", ["gcm", "etm"])
def test_round_trip_with_aad(tmp_path: Path, mode):
    data = bytes(range(256)) * 3
    cipher = encrypt(tmp_path, mode, data=data)
    result, out = decrypt(tmp_path, cipher, mode)

    assert result.returncode == 0
    assert "[SUCCESS] Decryption completed successfully" in result.stdout
    assert out.read_bytes() == data


def test_gcm_file_layout_nonce_ciphertext_tag(tmp_path: Path):
    data = b"x" * 40
    cipher = encrypt(tmp_path, data=data)

    assert len(cipher.read_bytes()) == 12 + len(data) + 16


def test_gcm_nonce_is_random_per_run(tmp_path: Path):
    nonces = set()

    for _ in range(5):
        nonces.add(encrypt(tmp_path).read_bytes()[:12])

    assert len(nonces) == 5


def test_empty_aad_and_omitted_aad_are_equivalent(tmp_path: Path):
    cipher = encrypt(tmp_path, aad=None)

    ok_omitted, out1 = decrypt(tmp_path, cipher, aad=None, name="a.txt")
    ok_empty, out2 = decrypt(tmp_path, cipher, aad="", name="b.txt")

    assert ok_omitted.returncode == 0 and ok_empty.returncode == 0
    assert out1.read_bytes() == out2.read_bytes() == b"Hello GCM world"


def test_empty_input_file(tmp_path: Path):
    cipher = encrypt(tmp_path, data=b"")
    result, out = decrypt(tmp_path, cipher)

    assert result.returncode == 0
    assert out.read_bytes() == b""


@pytest.mark.parametrize("mode", ["gcm", "etm"])
def test_wrong_aad_fails_without_output(tmp_path: Path, mode):
    cipher = encrypt(tmp_path, mode)
    result, out = decrypt(tmp_path, cipher, mode, aad="deadbeef")

    assert result.returncode == 1
    assert "[ERROR] Authentication failed" in result.stderr
    assert not out.exists()
    assert "Hello" not in result.stdout


@pytest.mark.parametrize("mode", ["gcm", "etm"])
def test_wrong_key_fails_without_output(tmp_path: Path, mode):
    cipher = encrypt(tmp_path, mode)
    result, out = decrypt(tmp_path, cipher, mode, key=OTHER_KEY)

    assert result.returncode == 1
    assert "Authentication failed" in result.stderr
    assert not out.exists()


@pytest.mark.parametrize("mode", ["gcm", "etm"])
def test_tampered_ciphertext_and_tag_fail(tmp_path: Path, mode):
    cipher = encrypt(tmp_path, mode)
    original = cipher.read_bytes()

    for index in (0, 13, len(original) // 2, len(original) - 1):
        tampered = bytearray(original)
        tampered[index] ^= 0x01
        bad = tmp_path / f"tampered_{index}.bin"
        bad.write_bytes(bytes(tampered))

        result, out = decrypt(tmp_path, bad, mode, name=f"should_fail_{index}.txt")

        assert result.returncode == 1, index
        assert "Authentication failed" in result.stderr
        assert not out.exists()


def test_existing_output_file_is_not_touched_on_failure(tmp_path: Path):
    cipher = encrypt(tmp_path)
    out = tmp_path / "out.txt"
    out.write_bytes(b"previous content")

    result, _ = decrypt(tmp_path, cipher, aad="00")

    assert result.returncode == 1
    assert out.read_bytes() == b"previous content"
    assert [p.name for p in tmp_path.iterdir() if p.name.endswith(".tmp")] == []


def test_fixed_nonce_via_iv_and_nonce_alias(tmp_path: Path):
    nonce = "000000000000000000000000"
    c1 = encrypt(tmp_path, aad="", extra=("--iv", nonce))
    data1 = c1.read_bytes()
    c2 = encrypt(tmp_path, aad="", extra=("--nonce", nonce))

    assert data1[:12] == bytes(12)
    assert c2.read_bytes() == data1

    body = tmp_path / "body.bin"
    body.write_bytes(data1[12:])
    result, out = decrypt(tmp_path, body, aad="", extra=("--nonce", nonce))

    assert result.returncode == 0
    assert out.read_bytes() == b"Hello GCM world"


def test_aad_rejected_for_non_aead_modes(tmp_path: Path):
    plain = tmp_path / "p.txt"
    plain.write_bytes(b"data")

    result = run_cli("--algorithm", "aes", "--mode", "cbc", "--encrypt", "--key", KEY,
                     "--input", str(plain), "--aad", "aa")

    assert result.returncode == 1
    assert "--aad" in result.stderr


def test_iv_still_rejected_on_encrypt_for_other_modes(tmp_path: Path):
    plain = tmp_path / "p.txt"
    plain.write_bytes(b"data")

    result = run_cli("--algorithm", "aes", "--mode", "ctr", "--encrypt", "--key", KEY,
                     "--input", str(plain), "--iv", "00" * 16)

    assert result.returncode == 1


@pytest.mark.parametrize("bad_aad", ["xyz", "abc", "wrongaad123"])
def test_invalid_hex_aad_is_error(tmp_path: Path, bad_aad):
    plain = tmp_path / "p.txt"
    plain.write_bytes(b"data")
    out = tmp_path / "o.bin"

    result = run_cli("--algorithm", "aes", "--mode", "gcm", "--encrypt", "--key", KEY,
                     "--input", str(plain), "--output", str(out), "--aad", bad_aad)

    assert result.returncode == 1
    assert not out.exists()


def test_too_short_input_is_error(tmp_path: Path):
    short = tmp_path / "short.bin"
    short.write_bytes(b"\x00" * 20)
    result, out = decrypt(tmp_path, short)

    assert result.returncode == 1
    assert not out.exists()


def test_ecb_and_other_modes_still_work(tmp_path: Path):
    plain = tmp_path / "p.bin"
    plain.write_bytes(b"regression check")
    enc = tmp_path / "e.bin"
    dec = tmp_path / "d.bin"

    for mode in ("ecb", "cbc", "cfb", "ofb", "ctr"):
        assert run_cli("--algorithm", "aes", "--mode", mode, "--encrypt", "--key", KEY,
                       "--input", str(plain), "--output", str(enc)).returncode == 0
        assert run_cli("--algorithm", "aes", "--mode", mode, "--decrypt", "--key", KEY,
                       "--input", str(enc), "--output", str(dec)).returncode == 0
        assert dec.read_bytes() == b"regression check"
