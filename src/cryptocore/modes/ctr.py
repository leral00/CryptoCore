"""Режим CTR (NIST SP 800-38A): 128-битный счётчик, без дополнения."""

from ..aes import new_cipher

from .ecb import BLOCK_SIZE


def _validate(key: bytes, iv: bytes) -> None:
    """Проверяет длину ключа и начального значения счётчика."""
    if len(key) != BLOCK_SIZE:
        raise ValueError("Для AES-128 ключ должен иметь размер 16 байт.")

    if len(iv) != BLOCK_SIZE:
        raise ValueError("IV должен иметь размер 16 байт.")


def _xor_bytes(a: bytes, b: bytes) -> bytes:
    """XOR двух последовательностей (по длине короткой)."""
    return bytes(x ^ y for x, y in zip(a, b))


def crypt_ctr(data: bytes, key: bytes, iv: bytes) -> bytes:
    """Шифрует/расшифровывает данные в режиме AES-CTR (операция симметрична).

    Счётчик — 128-битное число, увеличивается на 1 с переходом по модулю 2^128.

    Args:
        data: данные любой длины.
        key: ключ AES-128, 16 байт.
        iv: начальное значение счётчика, 16 байт.

    Returns:
        bytes: результат той же длины.

    Raises:
        ValueError: неверная длина ключа или IV.

    Security:
        Повтор (ключ, счётчик) полностью ломает конфиденциальность.
    """
    _validate(key, iv)

    cipher = new_cipher(key)

    counter = int.from_bytes(iv, byteorder="big")
    result = bytearray()

    for position in range(0, len(data), BLOCK_SIZE):
        counter_block = counter.to_bytes(
            BLOCK_SIZE,
            byteorder="big"
        )

        keystream = cipher.encrypt(counter_block)

        block = data[position:position + BLOCK_SIZE]

        result.extend(
            _xor_bytes(
                block,
                keystream[:len(block)]
            )
        )

        counter = (counter + 1) % (1 << 128)

    return bytes(result)


encrypt_ctr = crypt_ctr
decrypt_ctr = crypt_ctr

