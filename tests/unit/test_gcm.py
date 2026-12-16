import os
import random

import pytest
from Crypto.Cipher import AES

from cryptocore.modes.gcm import (
    GCM,
    GHASH,
    _build_tables,
    gcm_decrypt,
    gcm_encrypt,
    mult_gf,
)
from cryptocore.aead import AuthenticationError, NonceReuseError

K_ZERO = bytes(16)
K_NIST = bytes.fromhex("feffe9928665731c6d6a8f9467308308")
IV_NIST = bytes.fromhex("cafebabefacedbaddecaf888")
PT_NIST = bytes.fromhex(
    "d9313225f88406e5a55909c5aff5269a86a7a9531534f7da2e4c303d8a318a72"
    "1c3c0c95956809532fcf0e2449a6b525b16aedf5aa0de657ba637b391aafd255"
)
AAD_NIST = bytes.fromhex("feedfacedeadbeeffeedfacedeadbeefabaddad2")
VECTORS = [
    (K_ZERO, bytes(12), b"", b"", b"",
     "58e2fccefa7e3061367f1d57a4e7455a"),
    (K_ZERO, bytes(12), bytes(16), b"",
     bytes.fromhex("0388dace60b6a392f328c2b971b2fe78"),
     "ab6e47d42cec13bdf53a67b21257bddf"),
    (K_NIST, IV_NIST, PT_NIST, b"",
     bytes.fromhex(
         "42831ec2217774244b7221b784d0d49ce3aa212f2c02a4e035c17e2329aca12e"
         "21d514b25466931c7d8f6a5aac84aa051ba30b396a0aac973d58e091473f5985"),
     "4d5c2af327cd64a62cf35abd2ba6fab4"),
    (K_NIST, IV_NIST, PT_NIST[:60], AAD_NIST,
     bytes.fromhex(
         "42831ec2217774244b7221b784d0d49ce3aa212f2c02a4e035c17e2329aca12e"
         "21d514b25466931c7d8f6a5aac84aa051ba30b396a0aac973d58e091"),
     "5bc94fbc3221a5db94fae95ae7121a47"),
]


def reference(key, nonce, plaintext, aad):
    cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
    cipher.update(aad)
    return cipher.encrypt_and_digest(plaintext)


@pytest.mark.parametrize("key,nonce,plaintext,aad,ciphertext,tag", VECTORS)
def test_nist_known_answers(key, nonce, plaintext, aad, ciphertext, tag):
    result_ct, result_tag = gcm_encrypt(key, nonce, plaintext, aad)

    assert result_ct == ciphertext
    assert result_tag.hex() == tag
    assert gcm_decrypt(key, nonce, ciphertext, bytes.fromhex(tag), aad) == plaintext


def test_container_format_is_nonce_ciphertext_tag():
    data = GCM(K_NIST, IV_NIST).encrypt(PT_NIST[:60], AAD_NIST)

    assert data[:12] == IV_NIST
    assert data[-16:].hex() == "5bc94fbc3221a5db94fae95ae7121a47"
    assert len(data) == 12 + 60 + 16


@pytest.mark.parametrize("length", [0, 1, 15, 16, 17, 31, 32, 33, 100, 4096, 70000])
def test_round_trip_various_lengths(length):
    key = os.urandom(16)
    plaintext = os.urandom(length)
    aad = os.urandom(length % 37)

    data = GCM(key).encrypt(plaintext, aad)

    assert GCM(key).decrypt(data, aad) == plaintext


@pytest.mark.parametrize("pt_len", [0, 1, 16, 17, 100, 1000])
@pytest.mark.parametrize("aad_len", [0, 1, 15, 16, 17, 100, 1000])
def test_matches_reference_for_pt_and_aad_lengths(pt_len, aad_len):
    key, nonce = os.urandom(16), os.urandom(12)
    plaintext, aad = os.urandom(pt_len), os.urandom(aad_len)

    assert gcm_encrypt(key, nonce, plaintext, aad) == reference(key, nonce, plaintext, aad)


@pytest.mark.parametrize("nonce_len", [8, 11, 13, 16, 60, 100])
def test_non_96_bit_nonces_match_reference(nonce_len):
    key, nonce = os.urandom(16), os.urandom(nonce_len)
    plaintext, aad = os.urandom(77), os.urandom(21)

    assert gcm_encrypt(key, nonce, plaintext, aad) == reference(key, nonce, plaintext, aad)


@pytest.mark.parametrize("key_len", [16, 24, 32])
def test_other_key_sizes_match_reference(key_len):
    key, nonce = os.urandom(key_len), os.urandom(12)

    assert gcm_encrypt(key, nonce, b"x" * 50, b"aad") == reference(key, nonce, b"x" * 50, b"aad")


def test_empty_aad_equals_omitted_aad():
    key = os.urandom(16)
    ct1, tag1 = gcm_encrypt(key, bytes(12), b"hello")
    ct2, tag2 = gcm_encrypt(key, bytes(12), b"hello", b"")

    assert (ct1, tag1) == (ct2, tag2)
    assert GCM(key).decrypt(GCM(key).encrypt(b"hello", b""), b"") == b"hello"


def test_empty_plaintext_with_aad_authenticates_only():
    key = os.urandom(16)
    data = GCM(key).encrypt(b"", b"only aad")

    assert len(data) == 12 + 16
    assert GCM(key).decrypt(data, b"only aad") == b""

    with pytest.raises(AuthenticationError):
        GCM(key).decrypt(data, b"other aad")

def test_1000_nonces_are_unique():
    key = os.urandom(16)
    nonces = {GCM(key).nonce for _ in range(1000)}

    assert len(nonces) == 1000


def test_same_object_uses_fresh_nonce_each_encryption():
    gcm = GCM(os.urandom(16))
    seen = set()

    for _ in range(1000):
        data = gcm.encrypt(b"same message")
        assert data[:12] == gcm.nonce
        seen.add(gcm.nonce)

    assert len(seen) == 1000


def test_explicit_nonce_cannot_be_reused_on_same_object():
    gcm = GCM(os.urandom(16), os.urandom(12))
    gcm.encrypt(b"first")

    with pytest.raises(NonceReuseError):
        gcm.encrypt(b"second")


def test_invalid_arguments():
    with pytest.raises(ValueError):
        GCM(b"short")

    with pytest.raises(ValueError):
        GCM(os.urandom(16), b"")

    with pytest.raises(ValueError):
        GCM(os.urandom(16)).decrypt(b"x" * 27)

def test_chunked_aad_gives_same_result_as_bytes():
    key, nonce = os.urandom(16), os.urandom(12)
    aad = os.urandom(10000)
    expected = gcm_encrypt(key, nonce, b"payload", aad)

    def pieces(size):
        for position in range(0, len(aad), size):
            yield aad[position:position + size]

    for size in (1, 7, 16, 17, 1000, 4096):
        assert gcm_encrypt(key, nonce, b"payload", pieces(size)) == expected


def test_aad_from_file_object(tmp_path):
    key, nonce = os.urandom(16), os.urandom(12)
    aad = os.urandom(300_000)
    path = tmp_path / "aad.bin"
    path.write_bytes(aad)

    with path.open("rb") as stream:
        result = gcm_encrypt(key, nonce, b"payload", stream)

    assert result == reference(key, nonce, b"payload", aad)


def test_large_aad_streamed_without_building_it_in_memory():
    key, nonce = os.urandom(16), os.urandom(12)
    chunk = bytes(range(256)) * 256  # 64 КиБ
    repeats = 48                      # 3 МиБ

    def generator():
        for _ in range(repeats):
            yield chunk

    ct, tag = gcm_encrypt(key, nonce, b"payload", generator())

    assert (ct, tag) == reference(key, nonce, b"payload", chunk * repeats)
    assert gcm_decrypt(key, nonce, ct, tag, generator()) == b"payload"

def test_gf_multiplication_identities():
    one = 1 << 127
    x = random.getrandbits(128)

    assert mult_gf(x, one) == x
    assert mult_gf(one, x) == x
    assert mult_gf(x, 0) == 0
    assert mult_gf(x, 0x1234) == mult_gf(0x1234, x)


def test_gf_reduction_polynomial():
    x_to_127 = 1
    x_elem = 1 << 126
    assert mult_gf(x_to_127, x_elem) == 0xE1 << 120


def test_table_multiplication_matches_bitwise():
    for _ in range(50):
        h = random.getrandbits(128)
        tables = _build_tables(h)
        x = random.getrandbits(128)

        z = 0
        for table, byte in zip(tables, x.to_bytes(16, "big")):
            z ^= table[byte]

        assert z == mult_gf(x, h)


def test_ghash_streaming_matches_single_update():
    h = random.getrandbits(128)
    tables = _build_tables(h)
    data = os.urandom(1000)

    one = GHASH(tables)
    one.update(data)
    one.pad()

    parts = GHASH(tables)
    position = 0
    for size in (1, 15, 16, 17, 3, 100, 500, 348):
        parts.update(data[position:position + size])
        position += size
    parts.pad()

    assert one.value == parts.value

def test_decrypts_data_produced_by_reference():
    key, nonce = os.urandom(16), os.urandom(12)
    plaintext, aad = os.urandom(123), os.urandom(45)
    ct, tag = reference(key, nonce, plaintext, aad)

    assert GCM(key).decrypt(nonce + ct + tag, aad) == plaintext


def test_reference_decrypts_our_data():
    key = os.urandom(16)
    plaintext, aad = os.urandom(123), os.urandom(45)
    data = GCM(key).encrypt(plaintext, aad)

    cipher = AES.new(key, AES.MODE_GCM, nonce=data[:12])
    cipher.update(aad)

    assert cipher.decrypt_and_verify(data[12:-16], data[-16:]) == plaintext

@pytest.mark.parametrize("pt_len, aad_len", [(0, 0), (0, 20), (1, 0), (16, 13), (100, 64), (1000, 1000)])
def test_matches_openssl_via_cryptography(pt_len, aad_len):
    aead = pytest.importorskip("cryptography.hazmat.primitives.ciphers.aead")

    key, nonce = os.urandom(16), os.urandom(12)
    plaintext, aad = os.urandom(pt_len), os.urandom(aad_len)

    ours = GCM(key, nonce).encrypt(plaintext, aad)
    theirs = nonce + aead.AESGCM(key).encrypt(nonce, plaintext, aad)

    assert ours == theirs
    assert GCM(key).decrypt(theirs, aad) == plaintext
