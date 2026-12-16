"""Режим CFB-128 (NIST SP 800-38A), без дополнения."""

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


def encrypt_cfb(data: bytes, key: bytes, iv: bytes) -> bytes:
    """Шифрует данные в режиме AES-CFB-128 (длина шифртекста равна длине данных).

    Args:
        data: открытый текст любой длины.
        key: ключ AES-128, 16 байт.
        iv: случайный IV, 16 байт.

    Returns:
        bytes: шифртекст.

    Raises:
        ValueError: неверная длина ключа или IV.

    Security:
        Без аутентификации; IV нельзя использовать повторно с одним ключом.
    """
    _validate(key, iv)

    cipher = new_cipher(key)

    register = iv
    result = bytearray()

    for position in range(0, len(data), BLOCK_SIZE):
        block = data[position:position + BLOCK_SIZE]

        keystream = cipher.encrypt(register)

        encrypted = _xor_bytes(
            block,
            keystream[:len(block)]
        )

        result.extend(encrypted)

        if len(block) == BLOCK_SIZE:
            register = encrypted

    return bytes(result)


def decrypt_cfb(data: bytes, key: bytes, iv: bytes) -> bytes:
    """Расшифровывает AES-CFB-128.

    Args:
        data: шифртекст.
        key: ключ AES-128, 16 байт.
        iv: IV, 16 байт.

    Returns:
        bytes: открытый текст.

    Raises:
        ValueError: неверная длина ключа или IV.
    """
    _validate(key, iv)

    cipher = new_cipher(key)

    register = iv
    result = bytearray()

    for position in range(0, len(data), BLOCK_SIZE):
        block = data[position:position + BLOCK_SIZE]

        keystream = cipher.encrypt(register)

        decrypted = _xor_bytes(
            block,
            keystream[:len(block)]
        )

        result.extend(decrypted)

        if len(block) == BLOCK_SIZE:
            register = block

    return bytes(result)

