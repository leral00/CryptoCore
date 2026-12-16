import os

import pytest

from cryptocore.aead import AuthenticationError, EncryptThenMAC
from cryptocore.modes.gcm import GCM


def test_gcm_aad_tamper():
    key = os.urandom(16)
    gcm = GCM(key)
    data = gcm.encrypt(b"Secret message", b"correct_aad")

    result = None

    with pytest.raises(AuthenticationError):
        result = GCM(key, gcm.nonce).decrypt(data, b"wrong_aad")

    assert result is None


def test_gcm_missing_or_extra_aad_fails():
    key = os.urandom(16)
    data = GCM(key).encrypt(b"message", b"aad")

    with pytest.raises(AuthenticationError):
        GCM(key).decrypt(data, b"")

    data_no_aad = GCM(key).encrypt(b"message")

    with pytest.raises(AuthenticationError):
        GCM(key).decrypt(data_no_aad, b"aad")


def test_gcm_ciphertext_tamper_every_bit():
    key = os.urandom(16)
    aad = b"associated_data"
    data = GCM(key).encrypt(b"Another secret message", aad)

    for index in range(len(data)):
        for bit in range(8):
            tampered = bytearray(data)
            tampered[index] ^= 1 << bit

            with pytest.raises(AuthenticationError):
                GCM(key).decrypt(bytes(tampered), aad)


def test_gcm_truncated_or_extended_fails():
    key = os.urandom(16)
    data = GCM(key).encrypt(b"message to protect", b"aad")

    with pytest.raises(AuthenticationError):
        GCM(key).decrypt(data[:-1] + b"", b"aad")

    with pytest.raises(AuthenticationError):
        GCM(key).decrypt(data + b"\x00", b"aad")


def test_gcm_wrong_key_fails():
    data = GCM(os.urandom(16)).encrypt(b"message", b"aad")

    with pytest.raises(AuthenticationError):
        GCM(os.urandom(16)).decrypt(data, b"aad")

def test_etm_round_trip_and_format():
    etm = EncryptThenMAC(os.urandom(16))
    data = etm.encrypt(b"hello etm", b"aad")

    assert len(data) == 16 + len(b"hello etm") + 32
    assert etm.decrypt(data, b"aad") == b"hello etm"
    assert etm.decrypt(etm.encrypt(b"", b""), b"") == b""


def test_etm_aad_tamper():
    etm = EncryptThenMAC(os.urandom(16))
    data = etm.encrypt(b"Secret", b"correct")

    with pytest.raises(AuthenticationError):
        etm.decrypt(data, b"wrong")


def test_etm_every_bit_flip_detected():
    etm = EncryptThenMAC(os.urandom(16))
    data = etm.encrypt(b"Another secret message", b"aad")

    for index in range(len(data)):
        tampered = bytearray(data)
        tampered[index] ^= 0x01

        with pytest.raises(AuthenticationError):
            etm.decrypt(bytes(tampered), b"aad")


def test_etm_aad_ciphertext_boundary_is_unambiguous():
    etm = EncryptThenMAC(os.urandom(16))
    iv = bytes(16)
    a = etm.encrypt(b"abcd", b"efgh", iv=iv)

    with pytest.raises(AuthenticationError):
        etm.decrypt(a, b"gh")


def test_etm_uses_separate_keys():
    from cryptocore.aead.etm import _LABEL_ENC, _LABEL_MAC, derive_key

    master = os.urandom(16)

    assert derive_key(master, _LABEL_ENC, 16) != derive_key(master, _LABEL_MAC, 16)[:16]
    assert derive_key(master, _LABEL_ENC, 16) != master


def test_etm_wrong_key_fails():
    data = EncryptThenMAC(os.urandom(16)).encrypt(b"m", b"a")

    with pytest.raises(AuthenticationError):
        EncryptThenMAC(os.urandom(16)).decrypt(data, b"a")


def test_etm_unique_iv_per_encryption():
    etm = EncryptThenMAC(os.urandom(16))

    assert len({etm.encrypt(b"x")[:16] for _ in range(200)}) == 200
