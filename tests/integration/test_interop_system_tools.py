import hashlib
import shutil
import subprocess

import pytest

from cli_helpers import KEY, decrypt_file, encrypt_file, run_cryptocore, text

OPENSSL = shutil.which("openssl")
needs_openssl = pytest.mark.skipif(OPENSSL is None, reason="openssl не найден")


def _openssl(*args, data=None):
    result = subprocess.run([OPENSSL, *args], input=data, capture_output=True)
    if result.returncode != 0:
        pytest.skip("эта сборка openssl не поддерживает: " + " ".join(args))
    return result.stdout.decode().strip()


def _sample(tmp_path, size=4099):
    path = tmp_path / "sample.bin"
    path.write_bytes(bytes((i * 31 + 5) % 256 for i in range(size)))
    return path


@pytest.mark.skipif(shutil.which("sha256sum") is None, reason="нет sha256sum")
def test_sha256_matches_sha256sum(tmp_path):
    path = _sample(tmp_path)
    ours = text(run_cryptocore("dgst", "--algorithm", "sha256", "--input", str(path)).stdout)
    system = subprocess.run(["sha256sum", str(path)], capture_output=True, text=True).stdout

    assert ours.split()[0] == system.split()[0]


@needs_openssl
@pytest.mark.parametrize("algorithm,name", [("sha256", "sha256"), ("sha3-256", "sha3-256")])
def test_hash_matches_openssl_dgst(tmp_path, algorithm, name):
    path = _sample(tmp_path)
    ours = text(run_cryptocore("dgst", "--algorithm", algorithm, "--input", str(path)).stdout)
    reference = _openssl("dgst", f"-{name}", "-r", str(path))

    assert ours.split()[0] == reference.split()[0]


@needs_openssl
@pytest.mark.parametrize("algorithm,name", [("sha256", "SHA256"), ("sha3-256", "SHA3-256")])
def test_hmac_matches_openssl_mac(tmp_path, algorithm, name):
    path = _sample(tmp_path)
    key_hex = "000102030405060708090a0b0c0d0e0f"
    ours = text(run_cryptocore("dgst", "--algorithm", algorithm, "--hmac", "--key", key_hex,
                               "--input", str(path)).stdout).split()[0]
    reference = _openssl("mac", "-digest", name, "-macopt", f"hexkey:{key_hex}",
                         "-in", str(path), "HMAC")

    assert ours == reference.lower()


@needs_openssl
def test_cmac_matches_openssl_mac(tmp_path):
    path = _sample(tmp_path)
    ours = text(run_cryptocore("dgst", "--cmac", "--key", KEY, "--input", str(path)).stdout).split()[0]
    reference = _openssl("mac", "-cipher", "AES-128-CBC", "-macopt", f"hexkey:{KEY}",
                         "-in", str(path), "CMAC")

    assert ours == reference.lower()


@needs_openssl
@pytest.mark.parametrize("iterations,length", [(1, 20), (1000, 32), (4096, 16)])
def test_pbkdf2_matches_openssl_kdf(iterations, length):
    salt_hex = "73616c7453414c54"
    ours = text(run_cryptocore("derive", "--password", "password", "--salt", salt_hex,
                               "--iterations", str(iterations), "--length", str(length)).stdout)
    key_hex = ours.split()[0]
    reference = _openssl("kdf", "-keylen", str(length), "-kdfopt", "digest:SHA256",
                         "-kdfopt", "pass:password", "-kdfopt", f"hexsalt:{salt_hex}",
                         "-kdfopt", f"iter:{iterations}", "PBKDF2")

    assert key_hex == reference.replace(":", "").lower()
    assert key_hex == hashlib.pbkdf2_hmac("sha256", b"password", bytes.fromhex(salt_hex),
                                          iterations, length).hex()


def test_gcm_interoperates_with_openssl_backed_library(tmp_path):
    aead = pytest.importorskip("cryptography.hazmat.primitives.ciphers.aead")
    path = _sample(tmp_path, 1234)
    enc, dec = tmp_path / "s.enc", tmp_path / "s.dec"
    aad_hex = "aabbccddeeff"

    assert encrypt_file("gcm", path, enc, aad=aad_hex).returncode == 0
    raw = enc.read_bytes()
    nonce, body = raw[:12], raw[12:]
    assert aead.AESGCM(bytes.fromhex(KEY)).decrypt(nonce, body, bytes.fromhex(aad_hex)) == path.read_bytes()

    foreign_nonce = bytes(range(12))
    foreign = foreign_nonce + aead.AESGCM(bytes.fromhex(KEY)).encrypt(
        foreign_nonce, b"made by OpenSSL", bytes.fromhex(aad_hex))
    (tmp_path / "f.enc").write_bytes(foreign)

    result = decrypt_file("gcm", tmp_path / "f.enc", dec, aad=aad_hex)
    assert result.returncode == 0, text(result.stderr)
    assert dec.read_bytes() == b"made by OpenSSL"
