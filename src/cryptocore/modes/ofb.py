"""Режим OFB (NIST SP 800-38A), без дополнения."""

from ..aes import new_cipher

from .ecb import BLOCK_SIZE


def _validate(key: bytes, iv: bytes) -> None:
    """Проверяет длину ключа и IV."""
    if len(key) != BLOCK_SIZE:
        raise ValueError("Для AES-128 ключ должен иметь размер 16 байт.")

    if len(iv) != BLOCK_SIZE:
        raise ValueError("IV должен иметь размер 16 байт.")


def _xor_bytes(a: bytes, b: bytes) -> bytes:
    """XOR двух последовательностей (по длине короткой)."""
    return bytes(x ^ y for x, y in zip(a, b))


def crypt_ofb(data: bytes, key: bytes, iv: bytes) -> bytes:
    """Шифрует/расшифровывает данные в режиме AES-OFB (операция симметрична).

    Args:
        data: данные любой длины.
        key: ключ AES-128, 16 байт.
        iv: IV, 16 байт.

    Returns:
        bytes: результат той же длины.

    Raises:
        ValueError: неверная длина ключа или IV.

    Security:
        Повторное использование (ключ, IV) раскрывает XOR открытых текстов.
    """
    _validate(key, iv)

    cipher = new_cipher(key)

    register = iv
    result = bytearray()

    for position in range(0, len(data), BLOCK_SIZE):
        register = cipher.encrypt(register)

        block = data[position:position + BLOCK_SIZE]

        result.extend(
            _xor_bytes(
                block,
                register[:len(block)]
            )
        )

    return bytes(result)


encrypt_ofb = crypt_ofb
decrypt_ofb = crypt_ofb

