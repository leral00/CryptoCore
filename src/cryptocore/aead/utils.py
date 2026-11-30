from __future__ import annotations

from typing import Iterable, Iterator

DEFAULT_CHUNK_SIZE = 64 * 1024


def iter_chunks(data, chunk_size: int = DEFAULT_CHUNK_SIZE) -> Iterator[bytes]:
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
