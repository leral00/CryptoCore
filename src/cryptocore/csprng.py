"""Криптографически стойкий генератор случайных байт (cryptocore.csprng).

Источник случайности — ``os.urandom`` (системный CSPRNG).
"""

import os

KEY_SIZE = 16  # AES-128
IV_SIZE = 16


class CSPRNGError(RuntimeError):
    """Не удалось получить случайные байты от операционной системы."""


def generate_random_bytes(num_bytes: int) -> bytes:
    """Возвращает криптографически стойкие случайные байты.

    Args:
        num_bytes: количество байт, положительное целое.

    Returns:
        bytes: ровно ``num_bytes`` случайных байт.

    Raises:
        ValueError: ``num_bytes`` не положительное целое.
        CSPRNGError: источник случайности недоступен.

    Security:
        Использует ``os.urandom``; не заменяйте на ``random``.
    """

    if isinstance(num_bytes, bool) or not isinstance(num_bytes, int):
        raise ValueError("Количество байт должно быть целым числом.")

    if num_bytes <= 0:
        raise ValueError("Количество байт должно быть положительным.")

    try:
        data = os.urandom(num_bytes)
    except (OSError, NotImplementedError) as error:
        raise CSPRNGError(
            "Не удалось получить случайные байты от операционной системы "
            f"(os.urandom): {error}. Проверьте доступность /dev/urandom "
            "или системного генератора случайных чисел."
        ) from error

    if len(data) != num_bytes:
        raise CSPRNGError(
            f"Источник случайности вернул {len(data)} байт "
            f"вместо {num_bytes}."
        )

    return data


def generate_key() -> bytes:
    """Генерирует случайный ключ AES-128.

    Returns:
        bytes: 16 байт.
    """
    return generate_random_bytes(KEY_SIZE)


def generate_iv() -> bytes:
    """Генерирует случайный IV для блочных режимов.

    Returns:
        bytes: 16 байт.
    """
    return generate_random_bytes(IV_SIZE)
