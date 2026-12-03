import hashlib
import hmac as stdlib_hmac
import os

import pytest

from cryptocore.kdf import derive_key
from cryptocore.kdf.hkdf import derive_key as derive_key_direct

MASTER = b"0" * 32


def test_exported_from_package():
    assert derive_key is derive_key_direct


def test_deterministic_output():
    keys = {derive_key(MASTER, "encryption", 32) for _ in range(5)}

    assert len(keys) == 1


def test_formula_is_hmac_of_context_and_counter():
    context = b"encryption"
    expected = b"".join(
        stdlib_hmac.new(MASTER, context + i.to_bytes(4, "big"), hashlib.sha256).digest()
        for i in (1, 2, 3)
    )

    assert derive_key(MASTER, "encryption", 96) == expected
    assert derive_key(MASTER, "encryption", 40) == expected[:40]
    assert derive_key(MASTER, "encryption", 32) == expected[:32]


def test_context_separation():
    contexts = ["encryption", "authentication", "encryptio", "Encryption",
                "encryption ", "enc", "mac", "file:1", "file:2"]
    keys = [derive_key(MASTER, context, 32) for context in contexts]

    assert len(set(keys)) == len(contexts)


def test_different_contexts_look_independent():
    total = 0
    pairs = 0

    for i in range(40):
        a = int.from_bytes(derive_key(MASTER, f"context-{i}", 32), "big")
        b = int.from_bytes(derive_key(MASTER, f"context-{i + 1}", 32), "big")
        total += 256 - bin(a ^ b).count("1")
        pairs += 1

    assert 0.40 < total / (pairs * 256) < 0.60


def test_different_master_keys_give_different_keys():
    assert derive_key(b"a" * 32, "encryption") != derive_key(b"b" * 32, "encryption")


@pytest.mark.parametrize("length", [1, 16, 31, 32, 33, 64, 65, 100, 1000])
def test_arbitrary_length_is_exact(length):
    assert len(derive_key(MASTER, "ctx", length)) == length


def test_shorter_key_is_prefix_of_longer():
    long_key = derive_key(MASTER, "ctx", 200)

    for length in (1, 31, 32, 33, 100):
        assert derive_key(MASTER, "ctx", length) == long_key[:length]


def test_default_length_is_32():
    assert len(derive_key(MASTER, "ctx")) == 32


def test_bytes_and_str_context_are_equivalent():
    assert derive_key(MASTER, "encryption") == derive_key(MASTER, b"encryption")
    assert derive_key(MASTER, "ключ") == derive_key(MASTER, "ключ".encode("utf-8"))


def test_master_key_any_length():
    for size in (1, 16, 32, 64, 65, 200):
        key = os.urandom(size)

        assert derive_key(key, "ctx", 32) == stdlib_hmac.new(
            key, b"ctx" + (1).to_bytes(4, "big"), hashlib.sha256
        ).digest()


def test_hierarchy_from_password():
    from cryptocore.kdf import pbkdf2_hmac_sha256

    master = pbkdf2_hmac_sha256(b"correct horse", os.urandom(16), 50, 32)
    enc, mac = derive_key(master, "encryption", 16), derive_key(master, "authentication", 32)

    assert len(enc) == 16 and len(mac) == 32 and enc != mac[:16]


@pytest.mark.parametrize("length", [0, -1, 1.5, "32", None, True])
def test_invalid_length(length):
    with pytest.raises(ValueError):
        derive_key(MASTER, "ctx", length)


def test_empty_context_and_master_rejected():
    with pytest.raises(ValueError):
        derive_key(MASTER, "", 32)

    with pytest.raises(ValueError):
        derive_key(b"", "ctx", 32)


def test_invalid_types():
    with pytest.raises(TypeError):
        derive_key("not bytes", "ctx", 32)

    with pytest.raises(TypeError):
        derive_key(MASTER, 123, 32)
