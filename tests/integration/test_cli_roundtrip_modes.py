import hashlib
import hmac as std_hmac
import shutil
import subprocess

import pytest

from cli_helpers import (AAD, ALL_MODES, KEY, decrypt_file, encrypt_file,
                         run_cryptocore, text)

SIZES = [0, 1, 15, 16, 17, 31, 32, 33, 1000, 65537]


def _payload(size):
    return bytes((i * 7 + 3) % 256 for i in range(size))


@pytest.mark.parametrize("mode", ALL_MODES)
@pytest.mark.parametrize("size", SIZES)
def test_encrypt_decrypt_roundtrip(tmp_path, mode, size):
    plain = tmp_path / "plain.bin"
    enc = tmp_path / "enc.bin"
    dec = tmp_path / "dec.bin"
    data = _payload(size)
    plain.write_bytes(data)

    aad = AAD if mode in ("gcm", "etm") else None

    result = encrypt_file(mode, plain, enc, aad=aad)
    assert result.returncode == 0, text(result.stderr)
    assert enc.exists()

    result = decrypt_file(mode, enc, dec, aad=aad)
    assert result.returncode == 0, text(result.stderr)
    assert dec.read_bytes() == data


@pytest.mark.parametrize("mode", ["cbc", "cfb", "ofb", "ctr", "gcm", "etm"])
def test_ciphertext_differs_between_runs(tmp_path, mode):
    plain = tmp_path / "plain.bin"
    plain.write_bytes(b"A" * 64)
    first, second = tmp_path / "a.enc", tmp_path / "b.enc"

    assert encrypt_file(mode, plain, first).returncode == 0
    assert encrypt_file(mode, plain, second).returncode == 0
    assert first.read_bytes() != second.read_bytes()


def test_default_output_names(tmp_path):
    plain = tmp_path / "doc.txt"
    plain.write_bytes(b"default names")

    result = run_cryptocore("--algorithm", "aes", "--mode", "cbc", "--encrypt",
                            "--key", KEY, "--input", str(plain))
    assert result.returncode == 0, text(result.stderr)
    assert (tmp_path / "doc.txt.enc").exists()


@pytest.mark.parametrize("algorithm,reference", [
    ("sha256", hashlib.sha256),
    ("sha3-256", hashlib.sha3_256),
])
@pytest.mark.parametrize("size", [0, 1, 55, 56, 64, 135, 136, 137, 100000])
def test_hash_matches_reference(tmp_path, algorithm, reference, size):
    path = tmp_path / "data.bin"
    data = _payload(size)
    path.write_bytes(data)

    result = run_cryptocore("dgst", "--algorithm", algorithm, "--input", str(path))

    assert result.returncode == 0, text(result.stderr)
    assert text(result.stdout).strip() == f"{reference(data).hexdigest()}  {path}"


@pytest.mark.skipif(shutil.which("sha256sum") is None, reason="нет sha256sum")
def test_hash_output_is_accepted_by_sha256sum_check(tmp_path):
    path = tmp_path / "data.bin"
    path.write_bytes(_payload(5000))
    sums = tmp_path / "data.sha256"

    result = run_cryptocore("dgst", "--algorithm", "sha256", "--input", str(path),
                            "--output", str(sums))
    assert result.returncode == 0

    check = subprocess.run(["sha256sum", "-c", str(sums)], capture_output=True)
    assert check.returncode == 0, check.stderr


def test_hash_from_stdin(tmp_path):
    result = run_cryptocore("dgst", "--algorithm", "sha256", "--input", "-",
                            stdin_data=b"abc")
    assert result.returncode == 0
    assert text(result.stdout).startswith(hashlib.sha256(b"abc").hexdigest())


@pytest.mark.parametrize("algorithm,digestmod", [
    ("sha256", hashlib.sha256),
    ("sha3-256", hashlib.sha3_256),
])
def test_hmac_generate_and_verify(tmp_path, algorithm, digestmod):
    path = tmp_path / "msg.bin"
    path.write_bytes(_payload(3000))
    key_hex = "0b" * 20
    expected = std_hmac.new(bytes.fromhex(key_hex), path.read_bytes(), digestmod).hexdigest()
    mac_file = tmp_path / "msg.hmac"

    result = run_cryptocore("dgst", "--algorithm", algorithm, "--hmac", "--key", key_hex,
                            "--input", str(path), "--output", str(mac_file))
    assert result.returncode == 0, text(result.stderr)
    assert mac_file.read_text().split()[0] == expected

    ok = run_cryptocore("dgst", "--algorithm", algorithm, "--hmac", "--key", key_hex,
                        "--input", str(path), "--verify", str(mac_file))
    assert ok.returncode == 0
    assert "[OK]" in text(ok.stdout)


def test_hmac_verify_detects_modified_file_and_wrong_key(tmp_path):
    path = tmp_path / "msg.bin"
    path.write_bytes(b"important message")
    key_hex = "aa" * 16
    mac_file = tmp_path / "msg.hmac"
    run_cryptocore("dgst", "--algorithm", "sha256", "--hmac", "--key", key_hex,
                   "--input", str(path), "--output", str(mac_file))

    other = tmp_path / "other.bin"
    other.write_bytes(b"important messagE")
    bad_file = run_cryptocore("dgst", "--algorithm", "sha256", "--hmac", "--key", key_hex,
                              "--input", str(other), "--verify", str(mac_file))
    assert bad_file.returncode == 1
    assert "[ERROR]" in text(bad_file.stderr)

    bad_key = run_cryptocore("dgst", "--algorithm", "sha256", "--hmac", "--key", "bb" * 16,
                             "--input", str(path), "--verify", str(mac_file))
    assert bad_key.returncode == 1


def test_cmac_generate_and_verify(tmp_path):
    from cryptocore.mac.cmac import CMAC

    path = tmp_path / "msg.bin"
    path.write_bytes(_payload(777))
    mac_file = tmp_path / "msg.cmac"

    result = run_cryptocore("dgst", "--cmac", "--key", KEY, "--input", str(path),
                            "--output", str(mac_file))
    assert result.returncode == 0, text(result.stderr)
    assert mac_file.read_text().split()[0] == CMAC(bytes.fromhex(KEY)).compute(path.read_bytes())

    ok = run_cryptocore("dgst", "--cmac", "--key", KEY, "--input", str(path),
                        "--verify", str(mac_file))
    assert ok.returncode == 0

    path.write_bytes(path.read_bytes() + b"!")
    bad = run_cryptocore("dgst", "--cmac", "--key", KEY, "--input", str(path),
                         "--verify", str(mac_file))
    assert bad.returncode == 1


def test_derive_matches_reference_and_is_deterministic():
    args = ["derive", "--password", "correct horse", "--salt", "00112233445566778899aabbccddeeff",
            "--iterations", "1000", "--length", "32"]
    first = run_cryptocore(*args)
    second = run_cryptocore(*args)

    assert first.returncode == 0, text(first.stderr)
    assert first.stdout == second.stdout

    key_hex, salt_hex = text(first.stdout).split()
    expected = hashlib.pbkdf2_hmac("sha256", b"correct horse", bytes.fromhex(salt_hex),
                                   1000, 32).hex()
    assert key_hex == expected


def test_derive_random_salt_differs_and_output_file(tmp_path):
    out = tmp_path / "key.bin"
    first = run_cryptocore("derive", "--password", "pw", "--iterations", "100",
                           "--length", "16", "--output", str(out))
    second = run_cryptocore("derive", "--password", "pw", "--iterations", "100", "--length", "16")

    assert first.returncode == 0 and second.returncode == 0
    assert len(out.read_bytes()) == 16
    assert text(first.stdout) != text(second.stdout)


def test_derived_key_can_encrypt_file(tmp_path):
    derived = run_cryptocore("derive", "--password", "pw", "--salt", "00" * 16,
                             "--iterations", "100", "--length", "16")
    key_hex = text(derived.stdout).split()[0]

    plain = tmp_path / "p.txt"
    plain.write_bytes(b"secret")
    enc, dec = tmp_path / "p.enc", tmp_path / "p.dec"

    assert encrypt_file("gcm", plain, enc, key=key_hex, aad=AAD).returncode == 0
    assert decrypt_file("gcm", enc, dec, key=key_hex, aad=AAD).returncode == 0
    assert dec.read_bytes() == b"secret"
