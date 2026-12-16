"""HMAC по RFC 2104 / FIPS 198-1 поверх SHA-256 и SHA3-256."""

from __future__ import annotations

from ..hash import ALGORITHMS

IPAD_BYTE = 0x36
OPAD_BYTE = 0x5C


def constant_time_equal(a: bytes, b: bytes) -> bool:
    """Сравнивает два значения за время, не зависящее от позиции первого различия.

    Args:
        a: первое значение.
        b: второе значение.

    Returns:
        bool: True, если значения равны (разная длина даёт False).

    Security:
        Всегда используйте для сравнения тегов и MAC.
    """
    if len(a) != len(b):
        return False

    diff = 0

    for x, y in zip(a, b):
        diff |= x ^ y

    return diff == 0


def get_hash_function(name: str):
    """Возвращает класс хеш-функции по имени.

    Raises:
        ValueError: неизвестное имя.
    """
    try:
        return ALGORITHMS[name]
    except KeyError:
        raise ValueError(
            f"Неподдерживаемый алгоритм хеширования для HMAC: {name}. "
            f"Доступно: {', '.join(sorted(ALGORITHMS))}."
        )


class HMAC:
    """HMAC (RFC 2104) поверх SHA-256 или SHA3-256. Потоковый интерфейс.

    Example:
        >>> HMAC(b"key", "sha256").compute(b"msg")[:8]
        '2d93cbc1'
    """

    def __init__(self, key: bytes, hash_function: str = "sha256"):
        """Создаёт HMAC.

        Args:
            key: ключ (bytes-подобный); ключ длиннее блока хешируется.
            hash_function: ``sha256`` или ``sha3-256``.

        Raises:
            TypeError: ключ не bytes.
            ValueError: неизвестный алгоритм.
        """
        if not isinstance(key, (bytes, bytearray, memoryview)):
            raise TypeError("Ключ HMAC должен быть bytes.")

        self.hash_class = get_hash_function(hash_function)
        self.hash_name = hash_function
        self.block_size = self.hash_class.block_size
        self.digest_size = self.hash_class.digest_size
        self.key = self._process_key(bytes(key))

        ipad = self._xor_bytes(self.key, bytes([IPAD_BYTE]) * self.block_size)
        self._opad = self._xor_bytes(self.key, bytes([OPAD_BYTE]) * self.block_size)

        self._inner = self.hash_class()
        self._inner.update(ipad)

    def _process_key(self, key: bytes) -> bytes:
        """Приводит ключ к размеру блока хеш-функции."""
        if len(key) > self.block_size:
            key = self.hash_class(key).digest()

        if len(key) < self.block_size:
            key = key + b"\x00" * (self.block_size - len(key))

        return key

    @staticmethod
    def _xor_bytes(a: bytes, b: bytes) -> bytes:
        """Побайтовый XOR."""
        return bytes(x ^ y for x, y in zip(a, b))

    def midstates(self):
        """Возвращает промежуточные состояния SHA-256 после ipad/opad (для PBKDF2).

        Raises:
            ValueError: алгоритм не sha256.
        """
        if self.hash_name != "sha256":
            raise ValueError("midstates() поддерживается только для sha256.")

        ipad = self._xor_bytes(self.key, bytes([IPAD_BYTE]) * self.block_size)

        inner = self.hash_class()
        inner.update(ipad)
        outer = self.hash_class()
        outer.update(self._opad)

        return tuple(inner.h), tuple(outer.h)

    def update(self, data: bytes) -> None:
        """Добавляет данные сообщения."""
        self._inner.update(data)

    def copy(self) -> "HMAC":
        """Возвращает независимую копию с тем же ключом и состоянием."""
        clone = object.__new__(HMAC)
        clone.hash_class = self.hash_class
        clone.hash_name = self.hash_name
        clone.block_size = self.block_size
        clone.digest_size = self.digest_size
        clone.key = self.key
        clone._opad = self._opad
        clone._inner = self._inner.copy()
        return clone

    def digest(self) -> bytes:
        # digest() хешера работает на копии состояния, поэтому после него
        # можно продолжать update().
        """Возвращает тег; ``update`` после этого можно продолжать."""
        inner_hash = self._inner.digest()

        outer = self.hash_class()
        outer.update(self._opad)
        outer.update(inner_hash)
        return outer.digest()

    def hexdigest(self) -> str:
        """Возвращает тег в HEX."""
        return self.digest().hex()

    def compute(self, message: bytes) -> str:
        """Возвращает HEX-тег сообщения ``message`` (состояние не меняется)."""
        mac = self.copy()
        mac.update(message)
        return mac.hexdigest()

    def compute_stream(self, stream, chunk_size: int = 8192) -> str:
        """Возвращает HEX-тег данных потока (блоками по ``chunk_size``)."""
        mac = self.copy()

        while True:
            chunk = stream.read(chunk_size)

            if not chunk:
                break

            mac.update(chunk)

        return mac.hexdigest()

    def verify(self, expected_hex: str, message: bytes) -> bool:
        """Проверяет тег за постоянное время.

        Args:
            expected_hex: ожидаемый тег (HEX).
            message: сообщение.

        Returns:
            bool: True, если тег совпал.

        Raises:
            ValueError: ``expected_hex`` не HEX.
        """
        computed = bytes.fromhex(self.compute(message))
        return constant_time_equal(computed, bytes.fromhex(expected_hex))
