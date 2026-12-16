import hashlib
import os
import time

import pytest

from cryptocore.hash import new_hasher
from cryptocore.kdf import pbkdf2_hmac_sha256
from cryptocore.modes.cbc import decrypt_cbc, encrypt_cbc
from cryptocore.modes.cfb import encrypt_cfb
from cryptocore.modes.ctr import crypt_ctr
from cryptocore.modes.ecb import decrypt_ecb, encrypt_ecb
from cryptocore.modes.gcm import gcm_decrypt, gcm_encrypt
from cryptocore.modes.ofb import crypt_ofb

KEY = bytes(range(16))
IV = bytes(16)
DATA = bytes((i * 3) % 256 for i in range(64 * 1024))
MAX_SECONDS = 60.0


def _measure(label, function, size):
    started = time.perf_counter()
    function()
    elapsed = time.perf_counter() - started
    print(f"{label}: {size / 1024 / max(elapsed, 1e-9):.0f} КБ/с ({elapsed * 1000:.0f} мс)")
    return elapsed


@pytest.mark.parametrize("name,encrypt,decrypt", [
    ("ecb", lambda: encrypt_ecb(DATA, KEY), lambda c: decrypt_ecb(c, KEY)),
    ("cbc", lambda: encrypt_cbc(DATA, KEY, IV), lambda c: decrypt_cbc(c, KEY, IV)),
    ("ctr", lambda: crypt_ctr(DATA, KEY, IV), lambda c: crypt_ctr(c, KEY, IV)),
])
def test_aes_modes_throughput(name, encrypt, decrypt):
    holder = {}
    assert _measure(f"{name} шифрование", lambda: holder.update(c=encrypt()), len(DATA)) < MAX_SECONDS
    assert _measure(f"{name} расшифрование", lambda: holder.update(p=decrypt(holder["c"])), len(DATA)) < MAX_SECONDS
    assert holder["p"][:len(DATA)] == DATA


def test_stream_modes_throughput():
    assert _measure("cfb", lambda: encrypt_cfb(DATA, KEY, IV), len(DATA)) < MAX_SECONDS
    assert _measure("ofb", lambda: crypt_ofb(DATA, KEY, IV), len(DATA)) < MAX_SECONDS


def test_gcm_throughput():
    holder = {}
    nonce = bytes(12)
    assert _measure("gcm шифрование", lambda: holder.update(r=gcm_encrypt(KEY, nonce, DATA, b"aad")), len(DATA)) < MAX_SECONDS
    ciphertext, tag = holder["r"]
    assert _measure("gcm расшифрование", lambda: holder.update(p=gcm_decrypt(KEY, nonce, ciphertext, tag, b"aad")), len(DATA)) < MAX_SECONDS
    assert holder["p"] == DATA


@pytest.mark.parametrize("algorithm,reference", [("sha256", hashlib.sha256), ("sha3-256", hashlib.sha3_256)])
def test_hash_throughput(algorithm, reference):
    holder = {}

    def run():
        hasher = new_hasher(algorithm)
        hasher.update(DATA)
        holder["digest"] = hasher.hexdigest()

    assert _measure(algorithm, run, len(DATA)) < MAX_SECONDS
    assert holder["digest"] == reference(DATA).hexdigest()


def test_pbkdf2_scales_with_iterations():
    timings = {}
    for iterations in (1000, 4000, 16000):
        started = time.perf_counter()
        key = pbkdf2_hmac_sha256(b"password", b"salt" * 4, iterations, 32)
        timings[iterations] = time.perf_counter() - started
        assert key == hashlib.pbkdf2_hmac("sha256", b"password", b"salt" * 4, iterations, 32)
        print(f"pbkdf2 {iterations} итераций: {timings[iterations] * 1000:.0f} мс")

    assert timings[16000] < MAX_SECONDS
    assert timings[16000] * 2 > timings[1000]
