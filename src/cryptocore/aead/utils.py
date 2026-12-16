"""Вспомогательные функции для потоковой обработки данных (AAD и т. п.)."""

from __future__ import annotations

from typing import Iterable, Iterator

DEFAULT_CHUNK_SIZE = 64 * 1024


def iter_chunks(data, chunk_size: int = DEFAULT_CHUNK_SIZE) -> Iterator[bytes]:
    """Итерирует данные кусками фиксированного размера.

    Args:
        data: bytes-подобный объект, файловый объект с ``read`` или итерируемое
            из bytes; None даёт пустую последовательность.
        chunk_size: максимальный размер куска в байтах.

    Yields:
        bytes: очередной непустой кусок.
    """
    if data is None:
        return

    if isinstance(data, (bytes, bytearray, memoryview)):
        view = memoryview(data)

        for position in range(0, len(view), chunk_size):
            yield bytes(view[position:position + chunk_size])

        return

    if hasattr(data, "read"):
        while True:
            chunk = data.read(chunk_size)

            if not chunk:
                break

            yield bytes(chunk)

        return

    for chunk in data:  # type: Iterable[bytes]
        if chunk:
            yield bytes(chunk)
