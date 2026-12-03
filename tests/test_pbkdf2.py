import hashlib
import os
import shutil
import struct
import subprocess

import pytest

from cryptocore.kdf import (
    parse_salt,
    pbkdf2_hmac_sha256,
    pbkdf2_hmac_sha256_reference,
)
from cryptocore.kdf import _sha256_fast
from cryptocore.mac import HMAC

RFC_6070_INPUTS_SHA256 = [
    (b"password", b"salt", 1, 20, "120fb6cffcf8b32c43e7225256c4f837a86548c9"),
    (b"password", b"salt", 2, 20, "ae4d0c95af6b46d32d0adff928f06dd02a303f8e"),
    (b"password", b"salt", 4096, 20, "c5e478d59288c841aa530db6845c4c8d962893a0"),
    (b"passwordPASSWORDpassword", b"saltSALTsaltSALTsaltSALTsaltSALTsalt", 4096, 25,
     "348c89dbcbd32b2f32d814b8116e84cf2b17347ebc1800181c"),
    (b"pass\0word", b"sa\0lt", 4096, 16, "89b69d0516f829893c696226650a8687"),
]

RFC_7914 = [
    (b"passwd", b"salt", 1, 64,
     "55ac046e56e3089fec1691c22544b605f94185216dde0465e68b9d57c20dacbc"
     "49ca9cccf179b645991664b39d77ef317c71b845b1e30bd509112041d3a19783"),
]
RFC_7914_SLOW = (
    b"Password", b"NaCl", 80000, 64,
    "4ddcd8f60b98be21830cee5ef22701f9641a4418d04c0414aeff08876b34ab56"
    "a1d425a1225833549adb841b51c9b3176a272bdebba1d078478f62b397f33c8d",
)


@pytest.mark.parametrize("password,salt,iterations,dklen,expected", RFC_6070_INPUTS_SHA256)
def test_rfc_6070_inputs_with_hmac_sha256(password, salt, iterations, dklen, expected):
    result = pbkdf2_hmac_sha256(password, salt, iterations, dklen)

    assert result.hex() == expected
    assert result == hashlib.pbkdf2_hmac("sha256", password, salt, iterations, dklen)


@pytest.mark.parametrize("password,salt,iterations,dklen,expected", RFC_7914)
def test_rfc_7914_vectors(password, salt, iterations, dklen, expected):
    assert pbkdf2_hmac_sha256(password, salt, iterations, dklen).hex() == expected


@pytest.mark.skipif(
    os.getenv("CRYPTOCORE_RUN_SLOW_KDF_TESTS") != "1",
    reason="Медленный тест (около 17 с): запускается при CRYPTOCORE_RUN_SLOW_KDF_TESTS=1",
)
def test_rfc_7914_80000_iterations():
    password, salt, iterations, dklen, expected = RFC_7914_SLOW

    assert pbkdf2_hmac_sha256(password, salt, iterations, dklen).hex() == expected


def test_same_parameters_give_same_result():
    results = {pbkdf2_hmac_sha256(b"password", b"salt", 777, 32) for _ in range(5)}

    assert len(results) == 1


def test_different_inputs_give_different_keys():
    base = pbkdf2_hmac_sha256(b"password", b"salt", 100, 32)

    assert pbkdf2_hmac_sha256(b"passworD", b"salt", 100, 32) != base
    assert pbkdf2_hmac_sha256(b"password", b"salT", 100, 32) != base
    assert pbkdf2_hmac_sha256(b"password", b"salt", 101, 32) != base


@pytest.mark.parametrize("length", range(1, 101))
def test_every_length_from_1_to_100(length):
    result = pbkdf2_hmac_sha256(b"password", b"salt", 3, length)

    assert len(result) == length
    assert result == hashlib.pbkdf2_hmac("sha256", b"password", b"salt", 3, length)


def test_shorter_key_is_prefix_of_longer_key():
    long_key = pbkdf2_hmac_sha256(b"pw", b"salt", 10, 100)

    for length in (1, 31, 32, 33, 64, 65):
        assert pbkdf2_hmac_sha256(b"pw", b"salt", 10, length) == long_key[:length]


@pytest.mark.parametrize("password_length", [0, 1, 16, 63, 64, 65, 100, 1000])
@pytest.mark.parametrize("salt_length", [0, 1, 8, 16, 55, 56, 64, 200])
def test_arbitrary_password_and_salt_lengths(password_length, salt_length):
    password = os.urandom(password_length)
    salt = os.urandom(salt_length)

    assert pbkdf2_hmac_sha256(password, salt, 5, 40) == hashlib.pbkdf2_hmac(
        "sha256", password, salt, 5, 40
    )


@pytest.mark.parametrize("iterations", [1, 2, 3, 10, 999, 20000])
def test_matches_hashlib_for_iteration_counts(iterations):
    assert pbkdf2_hmac_sha256(b"pw", b"salt", iterations, 33) == hashlib.pbkdf2_hmac(
        "sha256", b"pw", b"salt", iterations, 33
    )


def test_random_parameters_match_hashlib():
    for _ in range(25):
        password = os.urandom(int.from_bytes(os.urandom(1), "big") % 150)
        salt = os.urandom(int.from_bytes(os.urandom(1), "big") % 150)
        iterations = 1 + int.from_bytes(os.urandom(1), "big")
        dklen = 1 + int.from_bytes(os.urandom(1), "big") % 100

        assert pbkdf2_hmac_sha256(password, salt, iterations, dklen) == hashlib.pbkdf2_hmac(
            "sha256", password, salt, iterations, dklen
        )


def test_fast_and_reference_implementations_agree():
    for iterations in (1, 2, 3, 50, 301):
        for dklen in (1, 20, 32, 33, 70):
            assert pbkdf2_hmac_sha256(b"secret", b"pepper", iterations, dklen) == \
                pbkdf2_hmac_sha256_reference(b"secret", b"pepper", iterations, dklen)


def test_uses_project_hmac_for_first_block():
    password, salt = b"password", b"salt"
    u1 = bytes.fromhex(HMAC(password, "sha256").compute(salt + (1).to_bytes(4, "big")))

    assert pbkdf2_hmac_sha256(password, salt, 1, 32) == u1


def test_fast_kernel_continues_from_hmac_midstates():
    inner, outer = HMAC(b"key").midstates()
    message = bytes(range(32))
    words = struct.unpack(">8I", message)

    result = struct.pack(">8I", *_sha256_fast.iterate(2, *inner, *outer, *words))
    expected_mac = bytes.fromhex(HMAC(b"key").compute(message))

    assert result == bytes(a ^ b for a, b in zip(message, expected_mac))


def test_midstates_only_for_sha256():
    with pytest.raises(ValueError):
        HMAC(b"key", "sha3-256").midstates()


def test_string_inputs_follow_the_task_skeleton():
    assert pbkdf2_hmac_sha256("password", "73616c74", 2, 20) == \
        pbkdf2_hmac_sha256(b"password", b"salt", 2, 20)
    assert pbkdf2_hmac_sha256("пароль", "fixedappsalt", 5, 16) == hashlib.pbkdf2_hmac(
        "sha256", "пароль".encode("utf-8"), b"fixedappsalt", 5, 16
    )


def test_parse_salt():
    assert parse_salt(b"\x01\x02") == b"\x01\x02"
    assert parse_salt("a1b2") == bytes.fromhex("a1b2")
    assert parse_salt("a1b") == b"a1b"
    assert parse_salt("xyz") == b"xyz"
    assert parse_salt("") == b""

    with pytest.raises(TypeError):
        parse_salt(123)


@pytest.mark.parametrize("iterations", [0, -1, 1.5, "10", None, True])
def test_invalid_iterations(iterations):
    with pytest.raises(ValueError):
        pbkdf2_hmac_sha256(b"p", b"s", iterations, 32)


@pytest.mark.parametrize("dklen", [0, -5, 2.0, "32", None, True])
def test_invalid_length(dklen):
    with pytest.raises(ValueError):
        pbkdf2_hmac_sha256(b"p", b"s", 1, dklen)


def test_invalid_types():
    with pytest.raises(TypeError):
        pbkdf2_hmac_sha256(123, b"s", 1, 32)

    with pytest.raises(TypeError):
        pbkdf2_hmac_sha256(b"p", None, 1, 32)


def test_accepts_bytearray_and_memoryview():
    expected = pbkdf2_hmac_sha256(b"pw", b"salt", 4, 32)

    assert pbkdf2_hmac_sha256(bytearray(b"pw"), memoryview(b"salt"), 4, 32) == expected

def _openssl_pbkdf2(password: str, salt_hex: str, iterations: int, length: int):
    openssl = shutil.which("openssl")

    if openssl is None:
        pytest.skip("OpenSSL не установлен или не найден в PATH.")

    result = subprocess.run(
        [openssl, "kdf", "-keylen", str(length),
         "-kdfopt", "digest:SHA256",
         "-kdfopt", f"pass:{password}",
         "-kdfopt", f"hexsalt:{salt_hex}",
         "-kdfopt", f"iter:{iterations}",
         "PBKDF2"],
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        pytest.skip(f"'openssl kdf' недоступен в этой версии OpenSSL: {result.stderr.strip()}")

    return result.stdout.strip().replace(":", "").lower()


@pytest.mark.parametrize("password,salt_hex,iterations,length", [
    ("test", "1234567890abcdef", 1000, 32),
    ("password", "73616c74", 1, 20),
    ("MySecurePassword123!", "a1b2c3d4e5f60123456789012345", 5000, 40),
    ("x", "00" * 16, 2, 100),
])
def test_matches_openssl_kdf(password, salt_hex, iterations, length):
    expected = _openssl_pbkdf2(password, salt_hex, iterations, length)
    ours = pbkdf2_hmac_sha256(password.encode(), bytes.fromhex(salt_hex), iterations, length)

    assert ours.hex() == expected
