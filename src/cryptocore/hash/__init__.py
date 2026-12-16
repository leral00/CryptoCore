"""Хеш-функции (cryptocore.hash): SHA-256 (FIPS 180-4) и SHA3-256 (FIPS 202).

Реализации написаны с нуля и предназначены для обучения; для
производственных задач используйте ``hashlib``.
"""

from .sha256 import SHA256
from .sha3_256 import SHA3_256

CHUNK_SIZE = 8192

ALGORITHMS = {
    "sha256": SHA256,
    "sha3-256": SHA3_256,
}


def new_hasher(algorithm: str):
    """Создаёт объект хеш-функции по имени.

    Args:
        algorithm: ``sha256`` или ``sha3-256``.

    Returns:
        Новый хешер с методами ``update``, ``digest``, ``hexdigest``.

    Raises:
        ValueError: неизвестный алгоритм.
    """
    try:
        return ALGORITHMS[algorithm]()
    except KeyError:
        raise ValueError(
            f"Неподдерживаемый алгоритм хеширования: {algorithm}. "
            f"Доступно: {', '.join(sorted(ALGORITHMS))}."
        )


def hash_stream(hasher, stream, chunk_size: int = CHUNK_SIZE) -> str:
    """Хеширует поток блоками.

    Args:
        hasher: объект хеш-функции.
        stream: файловый объект с ``read``.
        chunk_size: размер блока чтения.

    Returns:
        str: хеш в HEX.
    """
    while True:
        chunk = stream.read(chunk_size)

        if not chunk:
            break

        hasher.update(chunk)

    return hasher.hexdigest()


__all__ = ["SHA256", "SHA3_256", "ALGORITHMS", "CHUNK_SIZE", "new_hasher", "hash_stream"]
