"""Режим ECB и дополнение PKCS#7. ECB небезопасен для реальных данных."""

from ..aes import new_cipher


BLOCK_SIZE = 16


def pkcs7_pad(data: bytes) -> bytes:
    """Дополняет данные по PKCS#7 до кратности 16 байтам (всегда добавляется 1..16 байт)."""
    padding_length = BLOCK_SIZE - (len(data) % BLOCK_SIZE)
    return data + bytes([padding_length]) * padding_length


def pkcs7_unpad(data: bytes) -> bytes:
    """Снимает дополнение PKCS#7.

    Raises:
        ValueError: длина не кратна 16 или дополнение некорректно.
    """
    if not data or len(data) % BLOCK_SIZE != 0:
        raise ValueError("Некорректные данные для PKCS#7 padding.")

    padding_length = data[-1]

    if padding_length < 1 or padding_length > BLOCK_SIZE:
        raise ValueError("Некорректный PKCS#7 padding.")

    if data[-padding_length:] != bytes([padding_length]) * padding_length:
        raise ValueError("Некорректный PKCS#7 padding.")

    return data[:-padding_length]


def encrypt_ecb(data: bytes, key: bytes) -> bytes:
    """Шифрует данные в режиме AES-ECB с PKCS#7.

    Args:
        data: открытый текст.
        key: ключ AES-128, 16 байт.

    Returns:
        bytes: шифртекст (кратен 16 байтам).

    Raises:
        ValueError: длина ключа не 16 байт.

    Security:
        ECB не скрывает повторяющиеся блоки; применяйте только для тестов.
    """
    if len(key) != 16:
        raise ValueError("Для AES-128 ключ должен иметь размер 16 байт.")

    padded_data = pkcs7_pad(data)
    cipher = new_cipher(key)

    encrypted = bytearray()

    for position in range(0, len(padded_data), BLOCK_SIZE):
        block = padded_data[position:position + BLOCK_SIZE]
        encrypted.extend(cipher.encrypt(block))

    return bytes(encrypted)


def decrypt_ecb(data: bytes, key: bytes) -> bytes:
    """Расшифровывает AES-ECB и снимает PKCS#7.

    Args:
        data: шифртекст, кратный 16 байтам, непустой.
        key: ключ AES-128, 16 байт.

    Returns:
        bytes: открытый текст.

    Raises:
        ValueError: неверный ключ, длина данных или дополнение.
    """
    if len(key) != 16:
        raise ValueError("Для AES-128 ключ должен иметь размер 16 байт.")

    if not data or len(data) % BLOCK_SIZE != 0:
        raise ValueError("Размер зашифрованных данных должен быть кратен 16 байтам.")

    cipher = new_cipher(key)
    decrypted = bytearray()

    for position in range(0, len(data), BLOCK_SIZE):
        block = data[position:position + BLOCK_SIZE]
        decrypted.extend(cipher.decrypt(block))

    return pkcs7_unpad(bytes(decrypted))
