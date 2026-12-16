import json
from pathlib import Path

import pytest

from cryptocore.hash.sha256 import SHA256
from cryptocore.hash.sha3_256 import SHA3_256
from cryptocore.kdf.pbkdf2 import pbkdf2_hmac_sha256
from cryptocore.mac.cmac import CMAC
from cryptocore.mac.hmac import HMAC
from cryptocore.modes.cbc import decrypt_cbc, encrypt_cbc
from cryptocore.modes.cfb import decrypt_cfb, encrypt_cfb
from cryptocore.modes.ctr import crypt_ctr
from cryptocore.modes.ecb import decrypt_ecb, encrypt_ecb
from cryptocore.modes.gcm import gcm_decrypt, gcm_encrypt
from cryptocore.modes.ofb import crypt_ofb

KAT = json.loads((Path(__file__).parent / "kat_vectors.json").read_text(encoding="utf-8"))

PAD_BLOCK = b"\x10" * 16


def _message(case) -> bytes:
    if "message_hex" in case:
        return bytes.fromhex(case["message_hex"])
    rep = case["repeat"]
    return bytes.fromhex(rep["hex"]) * rep["count"]


def test_aes_sp800_38a_ecb():
    spec = KAT["aes_sp800_38a"]
    key = bytes.fromhex(spec["key"])
    data = bytes.fromhex(spec["plaintext"])
    expected = bytes.fromhex("".join(spec["ciphertext_blocks"]["ecb"]))

    padded = encrypt_ecb(data, key)
    assert padded[:len(expected)] == expected
    assert decrypt_ecb(padded, key) == data


def test_aes_sp800_38a_cbc():
    spec = KAT["aes_sp800_38a"]
    key = bytes.fromhex(spec["key"])
    iv = bytes.fromhex(spec["iv"])
    data = bytes.fromhex(spec["plaintext"])
    expected = bytes.fromhex("".join(spec["ciphertext_blocks"]["cbc"]))

    padded = encrypt_cbc(data, key, iv)
    assert padded[:len(expected)] == expected
    assert decrypt_cbc(padded, key, iv) == data


@pytest.mark.parametrize("mode,encrypt,decrypt", [
    ("cfb128", encrypt_cfb, decrypt_cfb),
    ("ofb", crypt_ofb, crypt_ofb),
    ("ctr", crypt_ctr, crypt_ctr),
], ids=["cfb128", "ofb", "ctr"])
def test_aes_sp800_38a_stream_modes(mode, encrypt, decrypt):
    spec = KAT["aes_sp800_38a"]
    key = bytes.fromhex(spec["key"])
    iv = bytes.fromhex(spec["iv"] if mode != "ctr" else spec["counter"])
    data = bytes.fromhex(spec["plaintext"])
    expected = bytes.fromhex("".join(spec["ciphertext_blocks"][mode]))

    assert encrypt(data, key, iv) == expected
    assert decrypt(expected, key, iv) == data


@pytest.mark.parametrize("case", KAT["gcm_sp800_38d"], ids=lambda c: c["name"])
def test_gcm_sp800_38d(case):
    key = bytes.fromhex(case["key"])
    nonce = bytes.fromhex(case["nonce"])
    plaintext = bytes.fromhex(case["plaintext"])
    aad = bytes.fromhex(case["aad"])
    expected_ct = bytes.fromhex(case["ciphertext"])
    expected_tag = bytes.fromhex(case["tag"])

    ciphertext, tag = gcm_encrypt(key, nonce, plaintext, aad)
    assert ciphertext == expected_ct
    assert tag == expected_tag
    assert gcm_decrypt(key, nonce, expected_ct, expected_tag, aad) == plaintext


@pytest.mark.parametrize("case", KAT["sha256_fips180_4"], ids=lambda c: c["name"])
def test_sha256_fips180_4(case):
    hasher = SHA256()
    hasher.update(_message(case))
    assert hasher.hexdigest() == case["expected"]


@pytest.mark.parametrize("case", KAT["sha3_256_fips202"], ids=lambda c: c["name"])
def test_sha3_256_fips202(case):
    hasher = SHA3_256()
    hasher.update(_message(case))
    assert hasher.hexdigest() == case["expected"]


@pytest.mark.parametrize("case", KAT["hmac_rfc4231_sha256"], ids=lambda c: c["name"])
def test_hmac_rfc4231(case):
    mac = HMAC(bytes.fromhex(case["key_hex"]), "sha256")
    assert mac.compute(bytes.fromhex(case["data_hex"])) == case["mac_hex"]


def test_cmac_sp800_38b():
    spec = KAT["cmac_sp800_38b"]
    cmac = CMAC(bytes.fromhex(spec["key"]))
    assert cmac.k1.hex() == spec["subkeys"]["k1"]
    assert cmac.k2.hex() == spec["subkeys"]["k2"]
    for case in spec["vectors"]:
        assert cmac.compute(bytes.fromhex(case["message_hex"])) == case["mac_hex"], case["name"]


@pytest.mark.parametrize("case", KAT["pbkdf2_hmac_sha256"], ids=lambda c: c["name"])
def test_pbkdf2_rfc_vectors(case):
    derived = pbkdf2_hmac_sha256(
        bytes.fromhex(case["password_hex"]),
        bytes.fromhex(case["salt_hex"]),
        case["iterations"],
        case["length"],
    )
    assert derived.hex() == case["expected"]
