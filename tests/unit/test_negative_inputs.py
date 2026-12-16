import pytest

from cryptocore.aead import AuthenticationError, EncryptThenMAC
from cryptocore.kdf import derive_key, pbkdf2_hmac_sha256
from cryptocore.mac.cmac import CMAC
from cryptocore.mac.hmac import HMAC
from cryptocore.modes.cbc import decrypt_cbc, encrypt_cbc
from cryptocore.modes.cfb import decrypt_cfb, encrypt_cfb
from cryptocore.modes.ctr import crypt_ctr
from cryptocore.modes.ecb import decrypt_ecb, encrypt_ecb, pkcs7_unpad
from cryptocore.modes.gcm import GCM, gcm_decrypt, gcm_encrypt
from cryptocore.modes.ofb import crypt_ofb

KEY = bytes(16)
IV = bytes(16)

IV_MODES = [
    ("cbc", lambda d, k, i: encrypt_cbc(d, k, i)),
    ("cfb", lambda d, k, i: encrypt_cfb(d, k, i)),
    ("ofb", lambda d, k, i: crypt_ofb(d, k, i)),
    ("ctr", lambda d, k, i: crypt_ctr(d, k, i)),
]


@pytest.mark.parametrize("name,func", IV_MODES)
@pytest.mark.parametrize("bad_key", [b"", bytes(15), bytes(17), bytes(32)])
def test_wrong_key_length(name, func, bad_key):
    with pytest.raises(ValueError):
        func(b"data", bad_key, IV)


@pytest.mark.parametrize("name,func", IV_MODES)
@pytest.mark.parametrize("bad_iv", [b"", bytes(8), bytes(15), bytes(17), bytes(32)])
def test_malformed_iv(name, func, bad_iv):
    with pytest.raises(ValueError):
        func(b"data", KEY, bad_iv)


def test_ecb_wrong_key_length():
    for bad in (b"", bytes(8), bytes(24)):
        with pytest.raises(ValueError):
            encrypt_ecb(b"data", bad)
        with pytest.raises(ValueError):
            decrypt_ecb(bytes(16), bad)


@pytest.mark.parametrize("decrypt", [
    lambda d: decrypt_ecb(d, KEY),
    lambda d: decrypt_cbc(d, KEY, IV),
])
@pytest.mark.parametrize("bad_data", [b"", b"\x00" * 15, b"\x00" * 17])
def test_block_modes_reject_misaligned_ciphertext(decrypt, bad_data):
    with pytest.raises(ValueError):
        decrypt(bad_data)


@pytest.mark.parametrize("padded", [
    b"", b"\x00" * 15, b"A" * 15 + b"\x00", b"A" * 15 + b"\x11", b"A" * 14 + b"\x01\x02",
    b"A" * 12 + b"\x04\x04\x04\x05",
])
def test_invalid_pkcs7_padding(padded):
    with pytest.raises(ValueError):
        pkcs7_unpad(padded)


def test_wrong_key_usually_breaks_cbc_padding_or_garbles_data():
    data = b"secret message that is long enough"
    encrypted = encrypt_cbc(data, KEY, IV)
    try:
        assert decrypt_cbc(encrypted, bytes([1]) * 16, IV) != data
    except ValueError:
        pass


def test_gcm_authentication_failures():
    key, nonce = bytes(range(16)), bytes(range(12))
    ct, tag = gcm_encrypt(key, nonce, b"plain text here", b"aad")

    assert gcm_decrypt(key, nonce, ct, tag, b"aad") == b"plain text here"

    with pytest.raises(AuthenticationError):
        gcm_decrypt(key, nonce, ct, tag, b"wrong")
    with pytest.raises(AuthenticationError):
        gcm_decrypt(key, nonce, ct, tag, b"")
    with pytest.raises(AuthenticationError):
        gcm_decrypt(bytes(16), nonce, ct, tag, b"aad")
    with pytest.raises(AuthenticationError):
        gcm_decrypt(key, bytes(12), ct, tag, b"aad")
    with pytest.raises(AuthenticationError):
        gcm_decrypt(key, nonce, bytes([ct[0] ^ 1]) + ct[1:], tag, b"aad")
    with pytest.raises(AuthenticationError):
        gcm_decrypt(key, nonce, ct, bytes([tag[0] ^ 1]) + tag[1:], b"aad")
    with pytest.raises(ValueError):
        gcm_decrypt(key, nonce, ct, tag[:8], b"aad")


@pytest.mark.parametrize("bad_key", [b"", bytes(15), bytes(20), bytes(33)])
def test_gcm_invalid_key_and_nonce(bad_key):
    with pytest.raises(ValueError):
        gcm_encrypt(bad_key, bytes(12), b"x", b"")
    with pytest.raises(ValueError):
        gcm_encrypt(bytes(16), b"", b"x", b"")
    with pytest.raises(ValueError):
        GCM(bad_key)


def test_gcm_container_errors():
    gcm = GCM(bytes(16))
    data = gcm.encrypt(b"payload", b"a")

    with pytest.raises(ValueError):
        gcm.decrypt(data[:20], b"a")
    tampered = bytearray(data)
    tampered[14] ^= 1
    with pytest.raises(AuthenticationError):
        gcm.decrypt(bytes(tampered), b"a")


def test_gcm_nonce_reuse_is_refused():
    from cryptocore.aead import NonceReuseError

    gcm = GCM(bytes(16), nonce=bytes(12))
    gcm.encrypt(b"first", b"")
    with pytest.raises(NonceReuseError):
        gcm.encrypt(b"second", b"")


def test_gcm_type_errors():
    with pytest.raises(TypeError):
        gcm_encrypt(bytes(16), bytes(12), "text", b"")


def test_hmac_invalid_usage():
    with pytest.raises(ValueError):
        HMAC(b"key", "md5")
    with pytest.raises(TypeError):
        HMAC("key", "sha256")

    mac = HMAC(b"key", "sha256")
    assert mac.verify(mac.compute(b"msg"), b"msg") is True
    assert mac.verify(mac.compute(b"msg"), b"msG") is False
    assert HMAC(b"other", "sha256").verify(mac.compute(b"msg"), b"msg") is False
    assert mac.verify("00" * 32, b"msg") is False
    with pytest.raises(ValueError):
        mac.verify("not-hex", b"msg")


def test_cmac_invalid_usage():
    for bad in (b"", bytes(15), bytes(17), bytes(32)):
        with pytest.raises(ValueError):
            CMAC(bad)

    mac = CMAC(bytes(16))
    assert mac.verify(mac.compute(b"msg"), b"msg") is True
    assert mac.verify(mac.compute(b"msg"), b"msg!") is False
    assert CMAC(bytes([1]) * 16).verify(mac.compute(b"msg"), b"msg") is False


@pytest.mark.parametrize("kwargs", [
    {"iterations": 0}, {"iterations": -1}, {"dklen": 0}, {"dklen": -5},
])
def test_pbkdf2_invalid_parameters(kwargs):
    params = {"iterations": 1, "dklen": 16, **kwargs}
    with pytest.raises(ValueError):
        pbkdf2_hmac_sha256(b"pw", b"salt", **params)


def test_pbkdf2_invalid_types():
    with pytest.raises(TypeError):
        pbkdf2_hmac_sha256(123, b"salt", 1, 16)
    with pytest.raises(TypeError):
        pbkdf2_hmac_sha256(b"pw", 123, 1, 16)


def test_key_hierarchy_invalid_parameters():
    for master, context, length in ((b"", "ctx", 16), (b"k", "", 16), (b"k", "ctx", 0),
                                    (b"k", "ctx", -1)):
        with pytest.raises(ValueError):
            derive_key(master, context, length)
    with pytest.raises(TypeError):
        derive_key("not-bytes", "ctx", 16)


def test_etm_errors_are_authentication_errors():
    etm = EncryptThenMAC(bytes(16))
    data = etm.encrypt(b"x", b"a")
    with pytest.raises(AuthenticationError):
        etm.decrypt(data, b"b")
