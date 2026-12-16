"""AES-GCM по NIST SP 800-38D: аутентифицированное шифрование с AAD.

Формат контейнера класса ``GCM``: ``nonce (12 байт) || шифртекст || тег (16 байт)``.
"""

from __future__ import annotations

from ..aes import new_cipher

from ..aead.errors import AuthenticationError, NonceReuseError
from ..aead.utils import DEFAULT_CHUNK_SIZE, iter_chunks
from ..csprng import generate_random_bytes
from ..mac.hmac import constant_time_equal

BLOCK_SIZE = 16
NONCE_SIZE = 12
TAG_SIZE = 16

MAX_PLAINTEXT_BYTES = (1 << 36) - 32

_REDUCTION = 0xE1 << 120
_MASK_32 = 0xFFFFFFFF
_CTR_CHUNK = 4096 * BLOCK_SIZE

def mult_gf(x: int, y: int) -> int:
    """Умножение в GF(2^128) по алгоритму 1 из NIST SP 800-38D (эталонная реализация).

    Args:
        x: первый операнд (128-битное целое).
        y: второй операнд.

    Returns:
        int: произведение.
    """
    z = 0
    v = y

    for i in range(127, -1, -1):
        if (x >> i) & 1:
            z ^= v

        if v & 1:
            v = (v >> 1) ^ _REDUCTION
        else:
            v >>= 1

    return z


def _build_tables(h: int) -> list[list[int]]:
    """Строит таблицы для быстрого умножения на H (по одной на байт блока)."""
    v = [0] * 128
    v[0] = h

    for k in range(1, 128):
        prev = v[k - 1]
        v[k] = (prev >> 1) ^ (_REDUCTION if prev & 1 else 0)

    tables = []

    for j in range(16):
        table = [0] * 256

        for b in range(1, 256):
            low = b & -b
            position = 7 - (low.bit_length() - 1)
            table[b] = table[b ^ low] ^ v[8 * j + position]

        tables.append(table)

    return tables


class GHASH:
    """Хеш GHASH (универсальный хеш GCM) с потоковым интерфейсом."""

    def __init__(self, tables: list[list[int]]):
        """Создаёт GHASH.

        Args:
            tables: таблицы, построенные для H = AES_K(0^128).
        """
        self._tables = tables
        self._y = 0
        self._buffer = bytearray()

    def _absorb(self, block: bytes) -> None:
        """Поглощает один полный 16-байтовый блок."""
        x = self._y ^ int.from_bytes(block, "big")
        z = 0

        for table, byte in zip(self._tables, x.to_bytes(BLOCK_SIZE, "big")):
            z ^= table[byte]

        self._y = z

    def update(self, data: bytes) -> None:
        """Добавляет данные (буферизует неполный блок)."""
        if self._buffer:
            need = BLOCK_SIZE - len(self._buffer)
            self._buffer += data[:need]
            data = data[need:]

            if len(self._buffer) < BLOCK_SIZE:
                return

            self._absorb(bytes(self._buffer))
            self._buffer.clear()

        full = len(data) - len(data) % BLOCK_SIZE

        for position in range(0, full, BLOCK_SIZE):
            self._absorb(data[position:position + BLOCK_SIZE])

        if full < len(data):
            self._buffer += data[full:]

    def pad(self) -> None:
        """Дополняет неполный блок нулями и поглощает его."""
        if self._buffer:
            self._buffer += bytes(BLOCK_SIZE - len(self._buffer))
            self._absorb(bytes(self._buffer))
            self._buffer.clear()

    @property
    def value(self) -> int:
        """Текущее значение GHASH как 128-битное целое."""
        return self._y


def _xor(a: bytes, b: bytes) -> bytes:
    """XOR двух байтовых строк; длина результата равна длине ``a``."""
    length = len(a)
    return (
        int.from_bytes(a, "big") ^ int.from_bytes(b[:length], "big")
    ).to_bytes(length, "big")


def _as_bytes(value, name: str) -> bytes:
    """Проверяет тип значения и приводит его к bytes.

    Raises:
        TypeError: значение не bytes-подобное.
    """
    if not isinstance(value, (bytes, bytearray, memoryview)):
        raise TypeError(f"{name} должен быть bytes.")

    return bytes(value)

class _GCMCore:
    """Ядро GCM: вычисление шифртекста и тега для заданных ключа и nonce."""

    def __init__(self, key: bytes):
        """Инициализирует AES и таблицы GHASH.

        Raises:
            TypeError: ключ не bytes.
            ValueError: длина ключа не 16, 24 или 32 байта.
        """
        key = _as_bytes(key, "Ключ")

        if len(key) not in (16, 24, 32):
            raise ValueError("Ключ AES должен иметь размер 16, 24 или 32 байта.")

        self._aes = new_cipher(key)
        self._tables = _build_tables(
            int.from_bytes(self._aes.encrypt(bytes(BLOCK_SIZE)), "big")
        )

    def _j0(self, nonce: bytes) -> bytes:
        """Строит начальный блок счётчика J0 из nonce."""
        if not nonce:
            raise ValueError("Nonce не может быть пустым.")

        if len(nonce) == NONCE_SIZE:
            return nonce + b"\x00\x00\x00\x01"

        ghash = GHASH(self._tables)
        ghash.update(nonce)
        ghash.pad()
        ghash.update(bytes(8) + (len(nonce) * 8).to_bytes(8, "big"))
        return ghash.value.to_bytes(BLOCK_SIZE, "big")

    def _keystream(self, j0: bytes, first_block: int, count: int) -> bytes:
        """Генерирует ключевой поток CTR для блоков ``first_block..``."""
        prefix = j0[:12]
        counter = int.from_bytes(j0[12:], "big")

        blocks = b"".join(
            prefix + ((counter + first_block + i) & _MASK_32).to_bytes(4, "big")
            for i in range(count)
        )

        return self._aes.encrypt(blocks)

    def _ctr(self, j0: bytes, data: bytes, on_output=None) -> bytes:
        """Применяет GCTR к данным, при необходимости передавая вывод в ``on_output``."""
        result = bytearray()
        block_index = 1

        for position in range(0, len(data), _CTR_CHUNK):
            chunk = data[position:position + _CTR_CHUNK]
            count = (len(chunk) + BLOCK_SIZE - 1) // BLOCK_SIZE
            out = _xor(chunk, self._keystream(j0, block_index, count))
            block_index += count

            if on_output is not None:
                on_output(out)

            result += out

        return bytes(result)

    def _tag(self, j0: bytes, ghash: GHASH, aad_len: int, ct_len: int) -> bytes:
        """Вычисляет тег GCM по состоянию GHASH и длинам AAD/шифртекста."""
        ghash.pad()
        ghash.update(
            (aad_len * 8).to_bytes(8, "big") + (ct_len * 8).to_bytes(8, "big")
        )
        s = ghash.value.to_bytes(BLOCK_SIZE, "big")
        return _xor(self._aes.encrypt(j0), s)

    def _absorb_aad(self, aad) -> tuple[GHASH, int]:
        """Подаёт AAD в GHASH и возвращает (GHASH, длина AAD)."""
        ghash = GHASH(self._tables)
        aad_len = 0

        for chunk in iter_chunks(aad, DEFAULT_CHUNK_SIZE):
            ghash.update(chunk)
            aad_len += len(chunk)

        ghash.pad()
        return ghash, aad_len

    def seal(self, nonce: bytes, plaintext: bytes, aad) -> tuple[bytes, bytes]:
        """Шифрует и вычисляет тег.

        Returns:
            tuple[bytes, bytes]: (шифртекст, тег).

        Raises:
            ValueError: открытый текст превышает лимит GCM.
        """
        if len(plaintext) > MAX_PLAINTEXT_BYTES:
            raise ValueError("Открытый текст превышает лимит GCM (2^36 - 32 байт).")

        j0 = self._j0(nonce)
        ghash, aad_len = self._absorb_aad(aad)

        ciphertext = self._ctr(j0, plaintext, on_output=ghash.update)
        tag = self._tag(j0, ghash, aad_len, len(ciphertext))

        return ciphertext, tag

    def open(self, nonce: bytes, ciphertext: bytes, tag: bytes, aad) -> bytes:
        """Проверяет тег и расшифровывает.

        Raises:
            ValueError: тег не 16 байт.
            AuthenticationError: тег не совпал.
        """
        if len(tag) != TAG_SIZE:
            raise ValueError("Тег GCM должен иметь размер 16 байт.")

        j0 = self._j0(nonce)
        ghash, aad_len = self._absorb_aad(aad)

        for position in range(0, len(ciphertext), DEFAULT_CHUNK_SIZE):
            ghash.update(ciphertext[position:position + DEFAULT_CHUNK_SIZE])

        expected = self._tag(j0, ghash, aad_len, len(ciphertext))

        if not constant_time_equal(expected, tag):
            raise AuthenticationError()

        return self._ctr(j0, ciphertext)


def gcm_encrypt(key: bytes, nonce: bytes, plaintext: bytes, aad=b"") -> tuple[bytes, bytes]:
    """Шифрует данные AES-GCM.

    Args:
        key: ключ AES, 16, 24 или 32 байта.
        nonce: уникальный для ключа nonce (рекомендуется 12 байт).
        plaintext: открытый текст.
        aad: ассоциированные данные (аутентифицируются, не шифруются).

    Returns:
        tuple[bytes, bytes]: (шифртекст, 16-байтовый тег).

    Raises:
        TypeError: аргумент не bytes.
        ValueError: неверная длина ключа, пустой nonce, слишком длинный текст.

    Security:
        Повтор пары (ключ, nonce) катастрофически ломает безопасность GCM.
    """
    return _GCMCore(key).seal(
        _as_bytes(nonce, "Nonce"), _as_bytes(plaintext, "Открытый текст"), aad
    )


def gcm_decrypt(key: bytes, nonce: bytes, ciphertext: bytes, tag: bytes, aad=b"") -> bytes:
    """Проверяет тег и расшифровывает AES-GCM.

    Args:
        key: ключ AES, 16, 24 или 32 байта.
        nonce: nonce, использованный при шифровании.
        ciphertext: шифртекст.
        tag: тег, 16 байт.
        aad: те же ассоциированные данные.

    Returns:
        bytes: открытый текст.

    Raises:
        AuthenticationError: тег не совпал (открытый текст не возвращается).
        ValueError: тег не 16 байт, пустой nonce, неверный ключ.
        TypeError: аргумент не bytes.
    """
    return _GCMCore(key).open(
        _as_bytes(nonce, "Nonce"),
        _as_bytes(ciphertext, "Шифртекст"),
        _as_bytes(tag, "Тег"),
        aad,
    )


class GCM:
    """Удобный объект AES-GCM с контейнером ``nonce || шифртекст || тег``.

    Если nonce не задан, для каждого шифрования генерируется новый случайный.
    Явно заданный nonce можно использовать только один раз.

    Example:
        >>> gcm = GCM(bytes(16))
        >>> gcm.decrypt(gcm.encrypt(b"data", b"hdr"), b"hdr")
        b'data'
    """

    def __init__(self, key: bytes, nonce: bytes | None = None):
        """Создаёт объект.

        Args:
            key: ключ AES, 16, 24 или 32 байта.
            nonce: явный nonce (для тестов) или None для случайного.

        Raises:
            ValueError: неверный ключ или пустой nonce.
        """
        self._core = _GCMCore(key)
        self._explicit_nonce = nonce is not None
        self._encrypted = False

        if nonce is None:
            self.nonce = generate_random_bytes(NONCE_SIZE)
        else:
            self.nonce = _as_bytes(nonce, "Nonce")

            if not self.nonce:
                raise ValueError("Nonce не может быть пустым.")

    def encrypt(self, plaintext: bytes, aad=b"") -> bytes:
        """Шифрует данные.

        Args:
            plaintext: открытый текст.
            aad: ассоциированные данные.

        Returns:
            bytes: ``nonce || шифртекст || тег``.

        Raises:
            NonceReuseError: повторное шифрование с явно заданным nonce.
        """
        if self._encrypted:
            if self._explicit_nonce:
                raise NonceReuseError(
                    "Nonce уже использован для шифрования. "
                    "Повтор (ключ, nonce) недопустим."
                )

            self.nonce = generate_random_bytes(NONCE_SIZE)

        self._encrypted = True

        ciphertext, tag = self._core.seal(
            self.nonce, _as_bytes(plaintext, "Открытый текст"), aad
        )

        return self.nonce + ciphertext + tag

    def decrypt(self, data: bytes, aad=b"") -> bytes:
        """Проверяет тег и расшифровывает контейнер.

        Args:
            data: ``nonce || шифртекст || тег``.
            aad: те же ассоциированные данные.

        Returns:
            bytes: открытый текст.

        Raises:
            ValueError: данные короче nonce + тег.
            AuthenticationError: тег не совпал.
        """
        data = _as_bytes(data, "Данные")
        nonce_size = len(self.nonce)

        if len(data) < nonce_size + TAG_SIZE:
            raise ValueError(
                "Данные слишком короткие: ожидаются nonce, шифртекст и тег (16 байт)."
            )

        nonce = data[:nonce_size]
        ciphertext = data[nonce_size:-TAG_SIZE]
        tag = data[-TAG_SIZE:]

        return self._core.open(nonce, ciphertext, tag, aad)


__all__ = [
    "GCM",
    "GHASH",
    "AuthenticationError",
    "NONCE_SIZE",
    "TAG_SIZE",
    "gcm_encrypt",
    "gcm_decrypt",
    "mult_gf",
]
