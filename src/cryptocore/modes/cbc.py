"""Режим CBC (NIST SP 800-38A) с дополнением PKCS#7."""

from ..aes import new_cipher

from .ecb import BLOCK_SIZE, pkcs7_pad, pkcs7_unpad


def _validate_key(key: bytes) -> None:
    """Проверяет длину ключа (16 байт)."""
    if len(key) != BLOCK_SIZE:
        raise ValueError("Для AES-128 ключ должен иметь размер 16 байт.")


def _validate_iv(iv: bytes) -> None:
    """Проверяет длину IV (16 байт)."""
    if len(iv) != BLOCK_SIZE:
        raise ValueError("IV должен иметь размер 16 байт.")


def _xor_blocks(a: bytes, b: bytes) -> bytes:
    """XOR двух блоков."""
    return bytes(x ^ y for x, y in zip(a, b))


def encrypt_cbc(data: bytes, key: bytes, iv: bytes) -> bytes:
    """Шифрует данные в режиме AES-CBC с PKCS#7.

    Args:
        data: открытый текст.
        key: ключ AES-128, 16 байт.
        iv: случайный непредсказуемый IV, 16 байт.

    Returns:
        bytes: шифртекст (IV в результат не входит).

    Raises:
        ValueError: неверная длина ключа или IV.

    Security:
        Не обеспечивает целостность; для защиты от подделки используйте GCM или ETM.
    """
    _validate_key(key)
    _validate_iv(iv)

    cipher = new_cipher(key)
    padded_data = pkcs7_pad(data)

    previous = iv
    result = bytearray()

    for position in range(0, len(padded_data), BLOCK_SIZE):
        block = padded_data[position:position + BLOCK_SIZE]

        encrypted = cipher.encrypt(
            _xor_blocks(block, previous)
        )

        result.extend(encrypted)
        previous = encrypted

    return bytes(result)


def decrypt_cbc(data: bytes, key: bytes, iv: bytes) -> bytes:
    """Расшифровывает AES-CBC и снимает PKCS#7.

    Args:
        data: шифртекст, кратный 16 байтам, непустой.
        key: ключ AES-128, 16 байт.
        iv: IV, 16 байт.

    Returns:
        bytes: открытый текст.

    Raises:
        ValueError: неверный ключ/IV/длина данных или дополнение.
    """
    _validate_key(key)
    _validate_iv(iv)

    if not data or len(data) % BLOCK_SIZE != 0:
        raise ValueError(
            "Размер зашифрованных данных должен быть кратен 16 байтам."
        )

    cipher = new_cipher(key)

    previous = iv
    result = bytearray()

    for position in range(0, len(data), BLOCK_SIZE):
        block = data[position:position + BLOCK_SIZE]

        decrypted = _xor_blocks(
            cipher.decrypt(block),
            previous
        )

        result.extend(decrypted)
        previous = block

    return pkcs7_unpad(bytes(result))
