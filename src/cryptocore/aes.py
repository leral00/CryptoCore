"""Блочный шифр AES (cryptocore.aes).

Единая точка доступа к блочному шифру AES для всех режимов работы и CMAC.
Реализация блока AES делегируется библиотеке PyCryptodome (единственная
внешняя зависимость проекта); режимы ECB, CBC, CFB, OFB, CTR, GCM и
AES-CMAC построены в самом CryptoCore поверх операции «шифрование одного
блока».

Размер блока всегда 16 байт; поддерживаются ключи 16, 24 и 32 байта
(AES-128, AES-192, AES-256).
"""

from __future__ import annotations

from Crypto.Cipher import AES as _AES

BLOCK_SIZE = 16
VALID_KEY_SIZES = (16, 24, 32)


def _check_key(key) -> bytes:
    """Проверяет тип и длину ключа и возвращает его как ``bytes``."""
    if not isinstance(key, (bytes, bytearray, memoryview)):
        raise TypeError("Ключ AES должен быть bytes.")

    key = bytes(key)

    if len(key) not in VALID_KEY_SIZES:
        raise ValueError("Ключ AES должен иметь размер 16, 24 или 32 байта.")

    return key


def _check_block(block, name: str) -> bytes:
    """Проверяет, что значение — ровно один 16-байтовый блок."""
    if not isinstance(block, (bytes, bytearray, memoryview)):
        raise TypeError(f"{name} должен быть bytes.")

    block = bytes(block)

    if len(block) != BLOCK_SIZE:
        raise ValueError(f"{name} должен иметь размер 16 байт.")

    return block


def new_cipher(key: bytes):
    """Создаёт объект AES (ECB, без дополнения) для повторного использования.

    Args:
        key: ключ AES, 16, 24 или 32 байта.

    Returns:
        Объект с методами ``encrypt(data)`` и ``decrypt(data)``, где длина
        ``data`` кратна 16 байтам. Предназначен для построения режимов
        работы; для шифрования данных напрямую не используйте.

    Raises:
        TypeError: ключ не является bytes.
        ValueError: недопустимая длина ключа.
    """
    return _AES.new(_check_key(key), _AES.MODE_ECB)


def encrypt_block(key: bytes, plaintext: bytes) -> bytes:
    """Шифрует один 16-байтовый блок (AES, без режима работы).

    Args:
        key: ключ AES, 16, 24 или 32 байта.
        plaintext: открытый блок, ровно 16 байт.

    Returns:
        bytes: зашифрованный блок, 16 байт.

    Raises:
        TypeError: аргумент не является bytes.
        ValueError: неверная длина ключа или блока.
    """
    block = _check_block(plaintext, "Блок")
    return new_cipher(key).encrypt(block)


def decrypt_block(key: bytes, ciphertext: bytes) -> bytes:
    """Расшифровывает один 16-байтовый блок (AES, без режима работы).

    Args:
        key: ключ AES, 16, 24 или 32 байта.
        ciphertext: зашифрованный блок, ровно 16 байт.

    Returns:
        bytes: открытый блок, 16 байт.

    Raises:
        TypeError: аргумент не является bytes.
        ValueError: неверная длина ключа или блока.
    """
    block = _check_block(ciphertext, "Блок")
    return new_cipher(key).decrypt(block)


__all__ = ["BLOCK_SIZE", "VALID_KEY_SIZES", "new_cipher", "encrypt_block", "decrypt_block"]
