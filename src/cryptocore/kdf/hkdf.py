"""Иерархия ключей: вывод независимых ключей из мастер-ключа и контекста.

Конструкция — HMAC-SHA256 в режиме счётчика (в духе NIST SP 800-108);
разные контексты дают независимые ключи.
"""

from __future__ import annotations

from ..mac import HMAC

HASH_LEN = 32
MAX_BLOCKS = 2 ** 32 - 1


def derive_key(master_key: bytes, context, length: int = 32) -> bytes:
    """Выводит ключ из мастер-ключа и контекста (иерархия ключей).

    HMAC-SHA256 в режиме счётчика: ``HMAC(master, context || INT32(i))``.
    Разные контексты дают независимые ключи.

    Args:
        master_key: мастер-ключ, непустой.
        context: назначение ключа (str или bytes), непустое.
        length: длина результата в байтах (по умолчанию 32).

    Returns:
        bytes: производный ключ.

    Raises:
        TypeError: неверный тип ключа или контекста.
        ValueError: пустой ключ/контекст или недопустимая длина.

    Example:
        >>> len(derive_key(b"master", "encryption", 16))
        16
    """
    if not isinstance(master_key, (bytes, bytearray, memoryview)):
        raise TypeError("Мастер-ключ должен быть bytes.")

    master_key = bytes(master_key)

    if not master_key:
        raise ValueError("Мастер-ключ не может быть пустым.")

    if isinstance(context, str):
        context = context.encode("utf-8")
    elif isinstance(context, (bytes, bytearray, memoryview)):
        context = bytes(context)
    else:
        raise TypeError("Контекст должен быть str или bytes.")

    if not context:
        raise ValueError("Контекст не может быть пустым: он идентифицирует назначение ключа.")

    if isinstance(length, bool) or not isinstance(length, int):
        raise ValueError("Длина ключа должна быть целым числом.")

    if length < 1:
        raise ValueError("Длина ключа должна быть не меньше 1 байта.")

    if (length + HASH_LEN - 1) // HASH_LEN > MAX_BLOCKS:
        raise ValueError("Запрошенная длина ключа слишком велика.")

    base = HMAC(master_key, "sha256")
    derived = b""
    counter = 1

    while len(derived) < length:
        mac = base.copy()
        mac.update(context + counter.to_bytes(4, "big"))
        derived += mac.digest()
        counter += 1

    return derived[:length]
