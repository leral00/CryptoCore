import pytest

from cryptocore.aead import AuthenticationError, EncryptThenMAC, derive_key

KEY = bytes(range(16))


def test_roundtrip_various_sizes():
    etm = EncryptThenMAC(KEY)
    for size in (0, 1, 15, 16, 17, 100, 4096):
        data = bytes((i * 5) % 256 for i in range(size))
        assert etm.decrypt(etm.encrypt(data, b"aad"), b"aad") == data


def test_container_layout():
    etm = EncryptThenMAC(KEY)
    data = etm.encrypt(b"x" * 40, b"")
    assert len(data) == 16 + 40 + 32


def test_fixed_iv_is_deterministic_and_random_iv_is_not():
    etm = EncryptThenMAC(KEY)
    iv = bytes(16)
    assert etm.encrypt(b"msg", b"a", iv=iv) == etm.encrypt(b"msg", b"a", iv=iv)
    assert etm.encrypt(b"msg", b"a") != etm.encrypt(b"msg", b"a")
    assert etm.encrypt(b"msg", b"a", iv=iv)[:16] == iv


def test_every_byte_flip_is_detected():
    etm = EncryptThenMAC(KEY)
    data = etm.encrypt(b"authenticated payload", b"hdr")

    for position in range(len(data)):
        tampered = bytearray(data)
        tampered[position] ^= 0x80
        with pytest.raises(AuthenticationError):
            etm.decrypt(bytes(tampered), b"hdr")


def test_wrong_aad_key_and_truncation():
    etm = EncryptThenMAC(KEY)
    data = etm.encrypt(b"payload", b"hdr")

    with pytest.raises(AuthenticationError):
        etm.decrypt(data, b"other")
    with pytest.raises(AuthenticationError):
        etm.decrypt(data, b"")
    with pytest.raises(AuthenticationError):
        EncryptThenMAC(bytes(16)).decrypt(data, b"hdr")
    with pytest.raises(AuthenticationError):
        etm.decrypt(data[:-1], b"hdr")
    with pytest.raises(ValueError):
        etm.decrypt(data[:47], b"hdr")


def test_aad_is_bound_with_length():
    etm = EncryptThenMAC(KEY)
    data = etm.encrypt(b"abc", b"xy")

    with pytest.raises(AuthenticationError):
        etm.decrypt(data, b"xyz")
    with pytest.raises(AuthenticationError):
        etm.decrypt(data, b"x")


@pytest.mark.parametrize("bad_key", [b"", b"short", bytes(15)])
def test_short_master_key_rejected(bad_key):
    with pytest.raises(ValueError):
        EncryptThenMAC(bad_key)


def test_non_bytes_key_rejected():
    with pytest.raises(TypeError):
        EncryptThenMAC("0123456789abcdef")


def test_invalid_iv_length():
    with pytest.raises(ValueError):
        EncryptThenMAC(KEY).encrypt(b"x", b"", iv=bytes(8))


def test_derive_key_properties():
    a = derive_key(KEY, b"label-a", 32)
    assert len(a) == 32
    assert a == derive_key(KEY, b"label-a", 32)
    assert a != derive_key(KEY, b"label-b", 32)
    assert a != derive_key(bytes(16), b"label-a", 32)
    assert derive_key(KEY, b"l", 100)[:32] == derive_key(KEY, b"l", 32)
    assert len(derive_key(KEY, b"l", 255 * 32)) == 255 * 32


@pytest.mark.parametrize("length", [0, -1, 255 * 32 + 1])
def test_derive_key_invalid_length(length):
    with pytest.raises(ValueError):
        derive_key(KEY, b"l", length)
