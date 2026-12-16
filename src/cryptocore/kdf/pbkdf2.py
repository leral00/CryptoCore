"""PBKDF2-HMAC-SHA256 по RFC 8018 (PKCS #5 v2.1).

Включает быструю реализацию и эталонную (``*_reference``) для сверки.
"""

from __future__ import annotations

import struct

from ..mac import HMAC
from . import _sha256_fast

HASH_LEN = 32
MAX_DKLEN = (2 ** 32 - 1) * HASH_LEN

_HEX_DIGITS = frozenset("0123456789abcdefABCDEF")


def parse_salt(salt) -> bytes:
    """Приводит соль к bytes.

    Args:
        salt: bytes, HEX-строка чётной длины или текст (UTF-8).

    Returns:
        bytes.

    Raises:
        TypeError: неверный тип.
    """
    if isinstance(salt, (bytes, bytearray, memoryview)):
        return bytes(salt)

    if isinstance(salt, str):
        if len(salt) % 2 == 0 and all(c in _HEX_DIGITS for c in salt):
            return bytes.fromhex(salt)

        return salt.encode("utf-8")

    raise TypeError("Соль должна быть bytes или str.")


def _parse_password(password) -> bytes:
    """Приводит пароль (str/bytes) к bytes."""
    if isinstance(password, str):
        return password.encode("utf-8")

    if isinstance(password, (bytes, bytearray, memoryview)):
        return bytes(password)

    raise TypeError("Пароль должен быть bytes или str.")


def _validate(iterations, dklen) -> None:
    """Проверяет число итераций и длину ключа."""
    if isinstance(iterations, bool) or not isinstance(iterations, int):
        raise ValueError("Число итераций должно быть целым числом.")

    if iterations < 1:
        raise ValueError("Число итераций должно быть не меньше 1.")

    if isinstance(dklen, bool) or not isinstance(dklen, int):
        raise ValueError("Длина ключа должна быть целым числом.")

    if dklen < 1:
        raise ValueError("Длина ключа должна быть не меньше 1 байта.")

    if dklen > MAX_DKLEN:
        raise ValueError("Запрошенная длина ключа превышает (2^32 - 1) * 32 байт.")


def pbkdf2_hmac_sha256(password, salt, iterations: int, dklen: int) -> bytes:
    """PBKDF2-HMAC-SHA256 (RFC 8018) — быстрая реализация.

    Args:
        password: пароль (bytes или str).
        salt: соль (bytes, HEX или текст).
        iterations: число итераций, >= 1.
        dklen: длина ключа в байтах, 1..(2^32-1)*32.

    Returns:
        bytes: производный ключ.

    Raises:
        TypeError: неверный тип пароля или соли.
        ValueError: недопустимые iterations или dklen.

    Security:
        Для защиты паролей используйте >= 100 000 итераций (OWASP: 600 000)
        и случайную соль >= 16 байт.
    """
    password = _parse_password(password)
    salt = parse_salt(salt)
    _validate(iterations, dklen)

    prf = HMAC(password, "sha256")
    inner_state, outer_state = prf.midstates()

    blocks_needed = (dklen + HASH_LEN - 1) // HASH_LEN
    derived = bytearray()

    for index in range(1, blocks_needed + 1):
        # U_1 = PRF(P, S || INT_32_BE(i))
        mac = prf.copy()
        mac.update(salt + index.to_bytes(4, "big"))
        u1 = mac.digest()

        if iterations == 1:
            derived += u1
            continue

        words = struct.unpack(">8I", u1)
        block = _sha256_fast.iterate(iterations, *inner_state, *outer_state, *words)
        derived += struct.pack(">8I", *block)

    return bytes(derived[:dklen])


def pbkdf2_hmac_sha256_reference(password, salt, iterations: int, dklen: int) -> bytes:
    """PBKDF2-HMAC-SHA256 — прямая эталонная реализация (медленная, для сверки).

    Аргументы и исключения те же, что у ``pbkdf2_hmac_sha256``.
    """
    password = _parse_password(password)
    salt = parse_salt(salt)
    _validate(iterations, dklen)

    prf = HMAC(password, "sha256")

    def hmac_sha256(message: bytes) -> bytes:
        """HMAC-SHA256 от ``message`` с ключом-паролем."""
        mac = prf.copy()
        mac.update(message)
        return mac.digest()

    blocks_needed = (dklen + HASH_LEN - 1) // HASH_LEN
    derived = b""

    for index in range(1, blocks_needed + 1):
        u_prev = hmac_sha256(salt + index.to_bytes(4, "big"))
        block = u_prev

        for _ in range(2, iterations + 1):
            u_curr = hmac_sha256(u_prev)
            block = bytes(a ^ b for a, b in zip(block, u_curr))
            u_prev = u_curr

        derived += block

    return derived[:dklen]
