"""AES-128-CMAC по NIST SP 800-38B / RFC 4493."""

from __future__ import annotations

from .hmac import constant_time_equal

BLOCK_SIZE = 16
_RB = 0x87


def _aes_block_encryptor(key: bytes):
    """Возвращает функцию шифрования одного блока AES."""
    from ..aes import new_cipher

    return new_cipher(key).encrypt


def _xor(a: bytes, b: bytes) -> bytes:
    """Побайтовый XOR двух блоков."""
    return bytes(x ^ y for x, y in zip(a, b))


def _shift_left_one(block: bytes) -> bytes:
    """Сдвиг 128-битного блока влево на 1 бит."""
    value = int.from_bytes(block, "big")
    return ((value << 1) & ((1 << 128) - 1)).to_bytes(BLOCK_SIZE, "big")


def _double(block: bytes) -> bytes:
    """Умножение на x в GF(2^128) (генерация подключей CMAC)."""
    shifted = _shift_left_one(block)

    if block[0] & 0x80:
        shifted = shifted[:-1] + bytes([shifted[-1] ^ _RB])

    return shifted


class CMAC:
    """AES-128-CMAC (NIST SP 800-38B). Потоковый интерфейс.

    Example:
        >>> mac = CMAC(bytes(16)); mac.update(b"msg"); len(mac.digest())
        16
    """

    def __init__(self, key: bytes):
        """Создаёт CMAC и подключи K1, K2.

        Args:
            key: ключ AES-128, 16 байт.

        Raises:
            ValueError: длина ключа не 16 байт.
        """
        if len(key) != 16:
            raise ValueError("Для AES-CMAC ключ должен иметь размер 16 байт (AES-128).")

        self._encrypt = _aes_block_encryptor(bytes(key))

        l_value = self._encrypt(b"\x00" * BLOCK_SIZE)
        self.k1 = _double(l_value)
        self.k2 = _double(self.k1)

        self._state = b"\x00" * BLOCK_SIZE
        self._buffer = b""

    def update(self, data: bytes) -> None:
        """Добавляет данные (можно вызывать многократно)."""
        data = self._buffer + bytes(data)

        if len(data) <= BLOCK_SIZE:
            self._buffer = data
            return

        keep = len(data) % BLOCK_SIZE or BLOCK_SIZE
        process_len = len(data) - keep

        state = self._state
        encrypt = self._encrypt

        for offset in range(0, process_len, BLOCK_SIZE):
            state = encrypt(_xor(state, data[offset:offset + BLOCK_SIZE]))

        self._state = state
        self._buffer = data[process_len:]

    def digest(self) -> bytes:
        """Возвращает тег (16 байт); состояние не меняется."""
        last = self._buffer

        if len(last) == BLOCK_SIZE:
            last_block = _xor(last, self.k1)
        else:
            padded = last + b"\x80" + b"\x00" * (BLOCK_SIZE - len(last) - 1)
            last_block = _xor(padded, self.k2)

        return self._encrypt(_xor(self._state, last_block))

    def hexdigest(self) -> str:
        """Возвращает тег в HEX."""
        return self.digest().hex()

    def compute(self, message: bytes) -> str:
        """Возвращает HEX-тег для ``данные_до_этого + message``, не меняя состояние."""
        clone = CMAC.__new__(CMAC)
        clone._encrypt = self._encrypt
        clone.k1, clone.k2 = self.k1, self.k2
        clone._state = self._state
        clone._buffer = self._buffer
        clone.update(message)
        return clone.hexdigest()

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
