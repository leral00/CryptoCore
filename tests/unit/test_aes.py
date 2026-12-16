import pytest

from cryptocore.aes import (BLOCK_SIZE, VALID_KEY_SIZES, decrypt_block, encrypt_block,
                            new_cipher)

PLAINTEXT = bytes.fromhex("00112233445566778899aabbccddeeff")
FIPS197 = [
    ("000102030405060708090a0b0c0d0e0f", "69c4e0d86a7b0430d8cdb78070b4c55a"),
    ("000102030405060708090a0b0c0d0e0f1011121314151617", "dda97ca4864cdfe06eaf70a0ec0d7191"),
    ("000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f",
     "8ea2b7ca516745bfeafc49904b496089"),
]


@pytest.mark.parametrize("key_hex,cipher_hex", FIPS197)
def test_fips197_vectors(key_hex, cipher_hex):
    key = bytes.fromhex(key_hex)
    ciphertext = encrypt_block(key, PLAINTEXT)

    assert ciphertext.hex() == cipher_hex
    assert decrypt_block(key, ciphertext) == PLAINTEXT


def test_constants():
    assert BLOCK_SIZE == 16
    assert VALID_KEY_SIZES == (16, 24, 32)


def test_roundtrip_many_blocks():
    key = bytes(range(16))
    for i in range(50):
        block = bytes((i + j * 3) % 256 for j in range(16))
        assert decrypt_block(key, encrypt_block(key, block)) == block


def test_accepts_bytearray_and_memoryview():
    key = bytearray(16)
    assert encrypt_block(key, bytearray(16)) == encrypt_block(bytes(16), memoryview(bytes(16)))


@pytest.mark.parametrize("length", [0, 1, 15, 17, 20, 31, 33, 64])
def test_invalid_key_length(length):
    with pytest.raises(ValueError):
        encrypt_block(bytes(length), bytes(16))
    with pytest.raises(ValueError):
        decrypt_block(bytes(length), bytes(16))
    with pytest.raises(ValueError):
        new_cipher(bytes(length))


@pytest.mark.parametrize("length", [0, 1, 15, 17, 32])
def test_invalid_block_length(length):
    with pytest.raises(ValueError):
        encrypt_block(bytes(16), bytes(length))
    with pytest.raises(ValueError):
        decrypt_block(bytes(16), bytes(length))


@pytest.mark.parametrize("bad", ["0" * 16, 123, None, [0] * 16])
def test_wrong_types(bad):
    with pytest.raises(TypeError):
        encrypt_block(bad, bytes(16))
    with pytest.raises(TypeError):
        encrypt_block(bytes(16), bad)
    with pytest.raises(TypeError):
        decrypt_block(bytes(16), bad)


def test_new_cipher_multi_block():
    cipher = new_cipher(bytes(16))
    data = bytes(range(32))
    assert len(cipher.encrypt(data)) == 32
    assert new_cipher(bytes(16)).decrypt(cipher.encrypt(data)) == data
