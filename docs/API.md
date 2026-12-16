# CryptoCore: документация API

Версия документа: **1.8.0** (Sprint 8). Документ описывает публичный интерфейс
Python-пакета `cryptocore` (каталог `src/cryptocore`). Консольный интерфейс
описан в [USERGUIDE.md](USERGUIDE.md), правила разработки — в
[DEVELOPMENT.md](DEVELOPMENT.md).

> **Статус.** CryptoCore — учебный проект. Алгоритмы реализованы для обучения и
> проверены по официальным тестовым векторам, но проект не проходил независимый
> криптографический аудит. Для защиты реальных данных используйте проверенные
> библиотеки (например, `cryptography`, libsodium).

## Содержание

1. [Версия и совместимость](#версия-и-совместимость)
2. [Общие соглашения](#общие-соглашения)
3. [Карта модулей и зависимости](#карта-модулей-и-зависимости)
4. [`cryptocore.aes`](#модуль-cryptocoreaes): блочный шифр
5. [`cryptocore.modes`](#модуль-cryptocoremodes): режимы ECB, CBC, CFB, OFB, CTR, GCM
6. [`cryptocore.hash`](#модуль-cryptocorehash): SHA-256, SHA3-256
7. [`cryptocore.mac`](#модуль-cryptocoremac): HMAC, AES-CMAC
8. [`cryptocore.kdf`](#модуль-cryptocorekdf): PBKDF2 и иерархия ключей
9. [`cryptocore.csprng`](#модуль-cryptocorecsprng): случайные байты
10. [`cryptocore.aead`](#модуль-cryptocoreaead): Encrypt-then-MAC и исключения
11. [`cryptocore.file_io`](#модуль-cryptocorefile_io): файлы
12. [Модули командной строки](#модули-командной-строки)
13. [Сводная таблица исключений](#сводная-таблица-исключений)

---

## Версия и совместимость

| Параметр | Значение |
|---|---|
| Версия пакета | `1.8.0` (`cryptocore.__version__`, `pyproject.toml`) |
| Python | 3.9 и новее (проверено на 3.12) |
| Внешняя зависимость | `pycryptodome >= 3.20` (только блочная операция AES, модуль `cryptocore.aes`) |
| Необязательные (тесты) | `pytest >= 8.0`, `cryptography >= 42.0`, OpenSSL, `sha256sum` |
| Платформы | Linux, macOS, Windows (чистый Python + PyCryptodome) |

Точные версии зависимостей, с которыми проект проверялся, зафиксированы в
`requirements-lock.txt`.

**Совместимость форматов** (не менялись с Sprint 6, сохраняются между версиями 1.6–1.8):

| Режим CLI | Формат файла |
|---|---|
| `ecb` | шифртекст с дополнением PKCS#7, без заголовка |
| `cbc`, `cfb`, `ofb`, `ctr` | `IV (16 байт) ‖ шифртекст` |
| `gcm` | `nonce (12 байт) ‖ шифртекст ‖ тег (16 байт)` |
| `etm` | `IV (16 байт) ‖ шифртекст ‖ тег HMAC-SHA256 (32 байта)` |

Результаты совместимы с OpenSSL (`enc -aes-128-*`), `sha256sum`, `openssl dgst`,
`openssl mac` и `openssl kdf` (см. `tests/integration/test_interop_system_tools.py`).

**Изменения по версиям** — в [CHANGELOG.md](../CHANGELOG.md). Публичный API
модулей, перечисленных ниже, считается стабильным в рамках `1.x`; имена с
префиксом `_` — внутренние и могут меняться без предупреждения.

## Общие соглашения

- Ключи, IV, nonce, теги — `bytes` (также принимаются `bytearray` и `memoryview`,
  если указано в описании). Строки `str` вместо `bytes` вызывают `TypeError`.
- Все режимы AES, кроме GCM, работают с **AES-128** (ключ 16 байт). GCM и
  `cryptocore.aes` принимают также 24- и 32-байтовые ключи.
- Нарушение формата аргументов (неверная длина ключа, пустой nonce и т. п.) —
  `ValueError`; неверный тип — `TypeError`.
- Провал проверки подлинности (AEAD) — `AuthenticationError`; открытый текст при
  этом **никогда не возвращается**.
- Сообщения об ошибках — на русском языке и не содержат секретных данных.
- Функции не изменяют переданные аргументы и не используют глобальное состояние
  (исключение: объект `GCM` запоминает использованный явный nonce).

## Карта модулей и зависимости

```mermaid
graph TD
    CLI[cli_parser.py<br/>CLI шифрования] --> MODES[modes<br/>ECB CBC CFB OFB CTR GCM]
    CLI --> AEAD[aead<br/>Encrypt-then-MAC]
    CLI --> DGST[dgst_cli.py]
    CLI --> DERIVE[derive_cli.py]
    CLI --> CSPRNG[csprng]
    CLI --> FILEIO[file_io]
    DGST --> HASH[hash<br/>SHA-256 SHA3-256]
    DGST --> MAC[mac<br/>HMAC CMAC]
    DERIVE --> KDF[kdf<br/>PBKDF2 key hierarchy]
    DERIVE --> CSPRNG
    DERIVE --> FILEIO
    KDF --> MAC
    AEAD --> MAC
    AEAD --> MODES
    AEAD --> CSPRNG
    MAC --> HASH
    MAC --> AES[aes]
    MODES --> AES
    AES --> PYCRYPTODOME[(PyCryptodome<br/>AES-ECB блок)]
```

Текстовый вариант (стрелка «→» означает «использует»):

```text
cli_parser ──→ modes ──→ aes ──→ PyCryptodome
    │            └────→ aead.errors
    ├────────→ aead (etm) ──→ mac ──→ hash
    │                  └───→ modes.ctr, csprng
    ├────────→ dgst_cli ───→ hash, mac
    ├────────→ derive_cli ─→ kdf ──→ mac
    └────────→ csprng, file_io
```

Слои: **aes** (единственная точка зависимости от PyCryptodome) → **hash**, **modes**
→ **mac** → **kdf**, **aead** → **CLI**. Циклических зависимостей нет.

---

## Модуль `cryptocore.aes`

Блочный шифр AES (FIPS-197). Единая точка доступа к блочной операции; режимы
работы и CMAC построены поверх неё.

Константы: `BLOCK_SIZE = 16`, `VALID_KEY_SIZES = (16, 24, 32)`.

### `encrypt_block(key, plaintext)`

Шифрует один 16-байтовый блок (AES без режима работы).

**Сигнатура:** `encrypt_block(key: bytes, plaintext: bytes) -> bytes`

**Параметры:**
- `key` (bytes): ключ AES, 16, 24 или 32 байта (AES-128/192/256).
- `plaintext` (bytes): открытый блок, ровно 16 байт.

**Возвращает:** `bytes` — зашифрованный блок, 16 байт.

**Исключения:**
- `TypeError`: аргумент не `bytes`/`bytearray`/`memoryview`.
- `ValueError`: недопустимая длина ключа или блока.

**Пример:**

```python
from cryptocore.aes import encrypt_block, decrypt_block

key = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
block = bytes.fromhex("00112233445566778899aabbccddeeff")
ciphertext = encrypt_block(key, block)
assert ciphertext.hex() == "69c4e0d86a7b0430d8cdb78070b4c55a"   # FIPS-197, приложение C
assert decrypt_block(key, ciphertext) == block
```

**Безопасность:** одиночный блок без режима работы детерминирован: одинаковые блоки
дают одинаковый шифртекст. Для шифрования данных используйте `cryptocore.modes`,
лучше всего GCM.

### `decrypt_block(key, ciphertext)`

Расшифровывает один 16-байтовый блок.

**Сигнатура:** `decrypt_block(key: bytes, ciphertext: bytes) -> bytes`

**Параметры, возвращаемое значение, исключения** — как у `encrypt_block`
(`ciphertext` — ровно 16 байт). **Пример** см. выше.

### `new_cipher(key)`

Создаёт объект AES-ECB для многократного использования (нужен режимам работы).

**Сигнатура:** `new_cipher(key: bytes)` → объект с методами `encrypt(data)` и
`decrypt(data)` (длина `data` кратна 16).

**Исключения:** `TypeError`, `ValueError` — как выше.

**Безопасность:** это низкоуровневый примитив; не применяйте его к данным напрямую.

---

## Модуль `cryptocore.modes`

Режимы работы AES. Каждый режим — отдельный подмодуль:
`cryptocore.modes.ecb`, `.cbc`, `.cfb`, `.ofb`, `.ctr`, `.gcm`.

Общие свойства режимов ECB/CBC/CFB/OFB/CTR: ключ — ровно 16 байт; IV — ровно
16 байт; IV **не секретен**, но для CBC/CFB должен быть непредсказуемым, а пара
(ключ, IV) не должна повторяться. Режимы не обеспечивают целостность: подмена
шифртекста не обнаруживается (для этого — GCM или `EncryptThenMAC`).

### `cryptocore.modes.ecb`

#### `encrypt_ecb(data, key)`

Шифрует данные в режиме ECB с дополнением PKCS#7.

**Сигнатура:** `encrypt_ecb(data: bytes, key: bytes) -> bytes`

**Параметры:** `data` — открытый текст любой длины (в том числе пустой);
`key` — 16 байт.

**Возвращает:** шифртекст; длина — кратное 16 число байт, всегда больше длины
`data` (минимум 1 байт дополнения).

**Исключения:** `ValueError` — ключ не 16 байт; `TypeError` — `data` не bytes.

**Пример:**

```python
from cryptocore.modes.ecb import encrypt_ecb, decrypt_ecb
key = bytes(16)
assert decrypt_ecb(encrypt_ecb(b"hello", key), key) == b"hello"
```

**Безопасность:** ECB шифрует одинаковые блоки одинаково и раскрывает структуру
данных. **Никогда не используйте ECB для нескольких блоков реальных данных**;
режим оставлен для тестов и демонстраций. Используйте GCM.

#### `decrypt_ecb(data, key)`

Расшифровывает ECB и снимает дополнение PKCS#7.

**Сигнатура:** `decrypt_ecb(data: bytes, key: bytes) -> bytes`

**Исключения:** `ValueError` — ключ не 16 байт, `data` пусто или не кратно 16
байтам, некорректное дополнение (часто означает неверный ключ).

#### `pkcs7_pad(data)` / `pkcs7_unpad(data)`

Дополнение PKCS#7 до 16 байт. `pkcs7_pad(data: bytes) -> bytes` всегда добавляет
1–16 байт. `pkcs7_unpad(data: bytes) -> bytes` выбрасывает `ValueError`, если
длина не кратна 16 или дополнение некорректно.

**Безопасность:** сообщение об ошибке дополнения не должно показываться
удалённому наблюдателю в системах с интерактивной расшифровкой (padding oracle);
в CBC всегда добавляйте аутентификацию.

### `cryptocore.modes.cbc`

#### `encrypt_cbc(data, key, iv)` / `decrypt_cbc(data, key, iv)`

AES-128-CBC с PKCS#7 (NIST SP 800-38A).

**Сигнатуры:**
`encrypt_cbc(data: bytes, key: bytes, iv: bytes) -> bytes`,
`decrypt_cbc(data: bytes, key: bytes, iv: bytes) -> bytes`

**Параметры:** `data` — открытый текст (шифрование) или шифртекст, кратный 16 и
непустой (расшифрование); `key` — 16 байт; `iv` — 16 байт.

**Возвращает:** шифртекст (без IV!) / открытый текст.

**Исключения:** `ValueError` — неверная длина ключа или IV, данные не кратны 16
(при расшифровании), некорректное дополнение.

**Пример:**

```python
import os
from cryptocore.modes.cbc import encrypt_cbc, decrypt_cbc
key, iv = os.urandom(16), os.urandom(16)
blob = iv + encrypt_cbc(b"secret", key, iv)           # IV хранится рядом с шифртекстом
assert decrypt_cbc(blob[16:], key, blob[:16]) == b"secret"
```

**Безопасность:** IV генерируйте заново для каждого сообщения
(`cryptocore.csprng.generate_iv`). Без аутентификации CBC уязвим к подмене и к
атакам padding oracle.

### `cryptocore.modes.cfb`

#### `encrypt_cfb(data, key, iv)` / `decrypt_cfb(data, key, iv)`

AES-128-CFB с сегментом 128 бит, без дополнения: длина шифртекста равна длине
данных (в том числе 0).

**Сигнатуры:** `encrypt_cfb(data: bytes, key: bytes, iv: bytes) -> bytes`,
`decrypt_cfb(...)` — те же параметры.

**Исключения:** `ValueError` — неверная длина ключа или IV.

**Безопасность:** не используйте IV повторно с одним ключом; целостность не
обеспечивается.

### `cryptocore.modes.ofb`

#### `crypt_ofb(data, key, iv)`

AES-128-OFB. Шифрование и расшифрование — одна и та же операция.

**Сигнатура:** `crypt_ofb(data: bytes, key: bytes, iv: bytes) -> bytes`

**Возвращает:** результат той же длины, что `data`.

**Исключения:** `ValueError` — неверная длина ключа или IV.

**Безопасность:** повтор пары (ключ, IV) раскрывает XOR двух открытых текстов.

### `cryptocore.modes.ctr`

#### `crypt_ctr(data, key, iv)`

AES-128-CTR. `iv` — начальное значение 128-битного счётчика, увеличивается на 1
для каждого блока (по модулю 2^128). Шифрование и расшифрование совпадают.

**Сигнатура:** `crypt_ctr(data: bytes, key: bytes, iv: bytes) -> bytes`

**Исключения:** `ValueError` — неверная длина ключа или IV.

**Пример:**

```python
from cryptocore.modes.ctr import crypt_ctr
key, iv = bytes(16), bytes(16)
assert crypt_ctr(crypt_ctr(b"data", key, iv), key, iv) == b"data"
```

**Безопасность:** повтор пары (ключ, счётчик) полностью ломает
конфиденциальность. Целостность не обеспечивается.

### `cryptocore.modes.gcm`

AES-GCM по NIST SP 800-38D. GHASH и умножение в GF(2^128) реализованы в проекте.

Константы: `BLOCK_SIZE = 16`, `NONCE_SIZE = 12`, `TAG_SIZE = 16`,
`MAX_PLAINTEXT_BYTES = 2**36 - 32`.

#### `gcm_encrypt(key, nonce, plaintext, aad=b"")`

**Сигнатура:**
`gcm_encrypt(key: bytes, nonce: bytes, plaintext: bytes, aad: bytes = b"") -> tuple[bytes, bytes]`

**Параметры:**
- `key` — 16, 24 или 32 байта;
- `nonce` — непустой; рекомендуется ровно 12 байт (другие длины обрабатываются
  через GHASH по стандарту);
- `plaintext` — открытый текст (может быть пустым), не более `MAX_PLAINTEXT_BYTES`;
- `aad` — ассоциированные данные: аутентифицируются, но не шифруются.

**Возвращает:** кортеж `(шифртекст, тег)`; длина шифртекста равна длине
открытого текста, тег — 16 байт.

**Исключения:** `TypeError` — аргумент не bytes; `ValueError` — неверная длина
ключа, пустой nonce, слишком длинный текст.

**Пример:**

```python
import os
from cryptocore.modes.gcm import gcm_encrypt, gcm_decrypt
key, nonce = os.urandom(16), os.urandom(12)
ct, tag = gcm_encrypt(key, nonce, b"hello", aad=b"header")
assert gcm_decrypt(key, nonce, ct, tag, aad=b"header") == b"hello"
```

**Безопасность:** **никогда не используйте один nonce дважды с одним ключом**:
это раскрывает XOR открытых текстов и позволяет подделывать теги. Генерируйте
nonce случайно (`os.urandom(12)`) и не шифруйте с одним ключом более ~2^32
сообщений.

#### `gcm_decrypt(key, nonce, ciphertext, tag, aad=b"")`

**Сигнатура:**
`gcm_decrypt(key: bytes, nonce: bytes, ciphertext: bytes, tag: bytes, aad: bytes = b"") -> bytes`

**Возвращает:** открытый текст — только если тег верен.

**Исключения:** `AuthenticationError` — тег не совпал (неверный ключ, nonce,
AAD, подмена шифртекста или тега); `ValueError` — тег не 16 байт, пустой nonce,
неверный ключ; `TypeError` — аргумент не bytes.

**Безопасность:** проверка тега выполняется **до** возврата данных, сравнение —
за постоянное время. При `AuthenticationError` не используйте и не логируйте
частично расшифрованные данные (их и нет).

#### `class GCM`

Удобная обёртка с контейнером `nonce ‖ шифртекст ‖ тег`.

- `GCM(key, nonce=None)`: `key` — 16/24/32 байта; `nonce=None` — для каждого
  шифрования генерируется новый случайный 12-байтовый nonce.
  Исключения: `ValueError`.
- `GCM.encrypt(plaintext, aad=b"") -> bytes`. С явным `nonce` второй вызов
  `encrypt` выбрасывает `NonceReuseError` (подкласс `ValueError`).
- `GCM.decrypt(data, aad=b"") -> bytes`. Исключения: `ValueError` — данные
  короче `nonce + тег`; `AuthenticationError` — проверка не пройдена.

```python
from cryptocore.modes.gcm import GCM
gcm = GCM(bytes(16))
blob = gcm.encrypt(b"payload", b"v1")
assert gcm.decrypt(blob, b"v1") == b"payload"
```

#### `class GHASH`, `mult_gf(x, y)`

Низкоуровневые примитивы GCM: `mult_gf(x: int, y: int) -> int` — умножение в
GF(2^128) по алгоритму 1 стандарта; `GHASH(tables)` — потоковый GHASH
(`update`, `pad`, `value`). Нужны для тестов и обучения; в прикладном коде
используйте `gcm_encrypt`/`gcm_decrypt`/`GCM`.

---

## Модуль `cryptocore.hash`

Хеш-функции SHA-256 (FIPS 180-4) и SHA3-256 (FIPS 202), написанные с нуля.
Обе дают дайджест 32 байта и имеют потоковый интерфейс.

Константы: `CHUNK_SIZE = 8192`, `ALGORITHMS = {"sha256": SHA256, "sha3-256": SHA3_256}`.

### `new_hasher(algorithm)`

**Сигнатура:** `new_hasher(algorithm: str) -> SHA256 | SHA3_256`

**Параметры:** `algorithm` — `"sha256"` или `"sha3-256"` (в нижнем регистре).

**Возвращает:** новый объект хеша.

**Исключения:** `ValueError` — неизвестный алгоритм.

### Классы `SHA256`, `SHA3_256` (общая база `BlockHash`)

| Метод / атрибут | Описание |
|---|---|
| `SHA256(data=b"")` | создание; `data` — необязательные начальные данные |
| `update(data: bytes) -> None` | добавить данные; `TypeError`, если не bytes |
| `digest() -> bytes` | дайджест, 32 байта; состояние не меняется |
| `hexdigest() -> str` | дайджест в HEX (64 символа) |
| `copy()` | независимая копия состояния |
| `hash(data: bytes) -> str` | сбросить состояние, хешировать `data`, вернуть HEX |
| `block_size`, `digest_size` | 64 / 32 для SHA-256; 136 / 32 для SHA3-256 |

**Пример:**

```python
from cryptocore.hash import new_hasher
h = new_hasher("sha256")
h.update(b"ab")
h.update(b"c")
assert h.hexdigest() == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
```

### `keccak_f1600(state)` (в `cryptocore.hash.sha3_256`)

Перестановка Keccak-f[1600] (24 раунда), на которой построена губка SHA3-256.

**Сигнатура:** `keccak_f1600(state: list[int]) -> list[int]`

**Параметры:** `state` — 25 64-битных слов. **Возвращает:** новое состояние из 25 слов.
Низкоуровневый примитив для обучения и тестов; для хеширования используйте `new_hasher("sha3-256")`.

### `hash_stream(hasher, stream, chunk_size=CHUNK_SIZE)`

Хеширует поток блоками; память не зависит от размера файла.

**Сигнатура:** `hash_stream(hasher, stream, chunk_size: int = 8192) -> str`

**Параметры:** `hasher` — объект из `new_hasher`; `stream` — объект с методом
`read(n) -> bytes` (например, файл, открытый в режиме `"rb"`).

**Возвращает:** HEX-дайджест.

```python
from cryptocore.hash import new_hasher, hash_stream
with open("big.iso", "rb") as f:
    print(hash_stream(new_hasher("sha3-256"), f))
```

**Безопасность:** SHA-256 и SHA3-256 не защищают от подделки без ключа; для
аутентификации используйте HMAC. Реализация учебная: она существенно медленнее
`hashlib` (см. `scripts/benchmark_hash.py`) и не рассчитана на устойчивость к
атакам по побочным каналам.

---

## Модуль `cryptocore.mac`

Коды аутентификации сообщений. Экспортирует `HMAC`, `CMAC`, `constant_time_equal`.

### `constant_time_equal(a, b)`

**Сигнатура:** `constant_time_equal(a: bytes, b: bytes) -> bool`

Сравнивает значения за время, не зависящее от позиции первого различия. Значения
разной длины дают `False`.

**Безопасность:** всегда используйте для сравнения MAC/тегов; обычный `==`
допускает атаку по времени.

### `get_hash_function(name)`

Возвращает класс хеш-функции для HMAC по имени.

**Сигнатура:** `get_hash_function(name: str) -> type`

**Параметры:** `name` — `"sha256"` или `"sha3-256"`.

**Возвращает:** класс `SHA256` или `SHA3_256` (из `cryptocore.hash`).

**Исключения:** `ValueError` — неизвестное имя.

```python
from cryptocore.mac.hmac import get_hash_function
assert get_hash_function("sha256")().digest_size == 32
```

### `class HMAC`

HMAC по RFC 2104 / FIPS 198-1 поверх SHA-256 или SHA3-256.

**Конструктор:** `HMAC(key: bytes, hash_function: str = "sha256")`

- `key` — ключ любой длины (длиннее блока — хешируется); пустой допускается;
- `hash_function` — `"sha256"` или `"sha3-256"`.
- Исключения: `TypeError` — ключ не bytes; `ValueError` — неизвестный алгоритм.

| Метод | Описание |
|---|---|
| `update(data: bytes) -> None` | добавить данные сообщения |
| `digest() -> bytes` | тег (32 байта); можно продолжать `update` |
| `hexdigest() -> str` | тег в HEX |
| `compute(message: bytes) -> str` | HEX-тег для `message`; состояние не меняется |
| `compute_stream(stream, chunk_size=8192) -> str` | HEX-тег потока (файла) |
| `verify(expected_hex: str, message: bytes) -> bool` | проверка за постоянное время; `ValueError`, если `expected_hex` не HEX |
| `copy() -> HMAC` | независимая копия |

**Пример (RFC 4231, тест 1):**

```python
from cryptocore.mac import HMAC
mac = HMAC(bytes.fromhex("0b" * 20), "sha256")
tag = mac.compute(b"Hi There")
assert tag == "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7"
assert mac.verify(tag, b"Hi There")
```

**Безопасность:** ключ HMAC должен быть случайным и не короче 16 байт (лучше 32);
сравнивайте теги только через `verify` / `constant_time_equal`; не используйте
один ключ для HMAC и шифрования (см. `kdf.derive_key`).

### `class CMAC`

AES-128-CMAC по NIST SP 800-38B / RFC 4493.

**Конструктор:** `CMAC(key: bytes)` — `key` ровно 16 байт, иначе `ValueError`.

| Метод | Описание |
|---|---|
| `update(data: bytes) -> None` | добавить данные |
| `digest() -> bytes` / `hexdigest() -> str` | тег, 16 байт / 32 HEX-символа |
| `compute(message: bytes) -> str` | HEX-тег для «накопленные данные + `message`» без изменения состояния |
| `verify(expected_hex: str, message: bytes) -> bool` | проверка за постоянное время; `ValueError`, если не HEX |

```python
from cryptocore.mac import CMAC
key = bytes.fromhex("2b7e151628aed2a6abf7158809cf4f3c")
assert CMAC(key).compute(b"") == "bb1d6929e95937287fa37d129b756746"   # SP 800-38B, пример 1
```

**Безопасность:** CMAC безопасен только для сообщений, длина которых
фиксирована или однозначно кодируется протоколом; ключ CMAC не должен
использоваться для шифрования.

---

## Модуль `cryptocore.kdf`

Экспортирует `pbkdf2_hmac_sha256`, `pbkdf2_hmac_sha256_reference`, `parse_salt`,
`derive_key`.

### `pbkdf2_hmac_sha256(password, salt, iterations, dklen)`

PBKDF2-HMAC-SHA256 по RFC 8018. Использует развёрнутый ускоренный цикл SHA-256
(`kdf/_sha256_fast.py`), результат идентичен `hashlib.pbkdf2_hmac`.

**Сигнатура:**
`pbkdf2_hmac_sha256(password: bytes | str, salt: bytes | str, iterations: int, dklen: int) -> bytes`

**Параметры:**
- `password` — `bytes` или `str` (кодируется UTF-8), любой длины, в том числе пустой;
- `salt` — `bytes`, либо `str`: HEX чётной длины интерпретируется как байты,
  иначе текст UTF-8 (см. `parse_salt`);
- `iterations` — целое ≥ 1;
- `dklen` — длина ключа в байтах, от 1 до `(2**32 − 1) · 32`.

**Возвращает:** `bytes` длиной `dklen`.

**Исключения:** `TypeError` — пароль или соль неверного типа; `ValueError` —
`iterations` или `dklen` не целые / меньше 1 / слишком велики.

**Пример (RFC 7914, раздел 11):**

```python
from cryptocore.kdf import pbkdf2_hmac_sha256
key = pbkdf2_hmac_sha256(b"passwd", b"salt", 1, 64)
assert key.hex().startswith("55ac046e56e3089fec1691c22544b605")
```

**Безопасность:** для хранения паролей используйте не менее 100 000 итераций
(рекомендация OWASP для PBKDF2-HMAC-SHA256 — 600 000) и случайную соль не короче
16 байт (`csprng.generate_random_bytes(16)`), уникальную для каждого пароля. Соль
не секретна. Чистый Python значительно медленнее `hashlib`; для серверных задач
предпочтительны Argon2/scrypt.

### `pbkdf2_hmac_sha256_reference(password, salt, iterations, dklen)`

Прямая эталонная реализация (медленная); параметры и исключения те же. Нужна
для сверки с быстрой версией в тестах.

### `parse_salt(salt)`

`parse_salt(salt: bytes | str) -> bytes`. `bytes` возвращается как есть; `str` —
HEX → байты, если строка состоит из hex-цифр чётной длины, иначе кодируется в
UTF-8. `TypeError` — другой тип.

### `derive_key(master_key, context, length=32)`

Иерархия ключей: независимые ключи из одного мастер-ключа. Конструкция:
`HMAC-SHA256(master_key, context ‖ INT32_BE(i))` для `i = 1, 2, …` (в духе NIST
SP 800-108, режим счётчика).

**Сигнатура:** `derive_key(master_key: bytes, context: str | bytes, length: int = 32) -> bytes`

**Параметры:** `master_key` — непустой bytes; `context` — непустая строка или
bytes, описывающая назначение ключа (`"encryption"`, `"authentication"`);
`length` — целое ≥ 1.

**Возвращает:** `bytes` длиной `length`. Результат детерминирован; разные
`context` дают независимые ключи.

**Исключения:** `TypeError` — неверный тип ключа или контекста; `ValueError` —
пустой ключ или контекст, нецелая/неположительная/слишком большая длина.

```python
from cryptocore.kdf import derive_key
master = bytes(range(32))
enc_key = derive_key(master, "encryption", 16)
mac_key = derive_key(master, "authentication", 32)
assert enc_key != mac_key[:16]
```

**Безопасность:** мастер-ключ должен быть случайным (не паролем): для паролей
сначала примените PBKDF2. Всегда используйте уникальные контексты на разные цели.

---

## Модуль `cryptocore.csprng`

Генератор случайных байт на основе `os.urandom` (системный CSPRNG).

Константы: `KEY_SIZE = 16`, `IV_SIZE = 16`. Исключение: `CSPRNGError(RuntimeError)`.

### `generate_random_bytes(num_bytes)`

**Сигнатура:** `generate_random_bytes(num_bytes: int) -> bytes`

**Параметры:** `num_bytes` — положительное целое (`bool` не допускается).

**Возвращает:** ровно `num_bytes` случайных байт.

**Исключения:** `ValueError` — не целое или не положительное; `CSPRNGError` —
источник случайности недоступен или вернул недостаточно данных.

```python
from cryptocore.csprng import generate_random_bytes
salt = generate_random_bytes(16)
```

**Безопасность:** для ключей, IV, nonce и солей используйте только этот модуль
или `os.urandom`; **никогда** `random` (предсказуем).

### `generate_key()` / `generate_iv()`

`generate_key() -> bytes` — случайный ключ AES-128 (16 байт);
`generate_iv() -> bytes` — случайный IV (16 байт). Исключения — как у
`generate_random_bytes`.

---

## Модуль `cryptocore.aead`

Экспортирует `AuthenticationError`, `NonceReuseError`, `EncryptThenMAC`,
`derive_key` (внутренняя функция вывода ключей ETM; не путать с
`cryptocore.kdf.derive_key`).

### `class AuthenticationError(Exception)`

Проверка подлинности не пройдена: изменён шифртекст, тег, nonce, AAD либо
указан неверный ключ. Сообщение по умолчанию: `"AAD mismatch or ciphertext tampered"`.

### `class NonceReuseError(ValueError)`

Повторное шифрование объектом `GCM` с тем же явно заданным nonce.

### `class EncryptThenMAC`

Аутентифицированное шифрование: AES-128-CTR + HMAC-SHA256. Из мастер-ключа
выводятся два независимых ключа (шифрование — 16 байт, MAC — 32 байта).
Формат контейнера: `IV (16) ‖ шифртекст ‖ тег (32)`; тег покрывает IV,
шифртекст, AAD и длину AAD.

Константы модуля `cryptocore.aead.etm`: `IV_SIZE = 16`, `ENC_KEY_SIZE = 16`,
`MAC_KEY_SIZE = 32`, `TAG_SIZE = 32`.

- `EncryptThenMAC(master_key: bytes)`. Исключения: `TypeError` — ключ не bytes;
  `ValueError` — ключ короче 16 байт.
- `encrypt(plaintext: bytes, aad: bytes = b"", iv: bytes | None = None) -> bytes`.
  `iv=None` — случайный IV. `ValueError` — IV не 16 байт.
- `decrypt(data: bytes, aad: bytes = b"") -> bytes`. Сначала проверяется тег
  (за постоянное время), затем расшифровывается. `ValueError` — данные короче
  48 байт; `AuthenticationError` — тег не совпал.

```python
from cryptocore.aead import EncryptThenMAC, AuthenticationError
etm = EncryptThenMAC(bytes(range(16)))
blob = etm.encrypt(b"payload", aad=b"v1")
assert etm.decrypt(blob, aad=b"v1") == b"payload"
try:
    etm.decrypt(blob, aad=b"v2")
except AuthenticationError:
    print("AAD не совпал")
```

**Безопасность:** IV генерируется случайно для каждого сообщения; фиксированный
`iv` допускается только в тестах. Мастер-ключ должен быть случайным.

### `derive_key(master_key, label, length)` (в `cryptocore.aead`)

`derive_key(master_key: bytes, label: bytes, length: int) -> bytes` — HMAC-SHA256
в режиме обратной связи; `length` от 1 до 8160, иначе `ValueError`.

### `iter_chunks(data, chunk_size=...)` (в `cryptocore.aead.utils`)

`iter_chunks(data, chunk_size: int = DEFAULT_CHUNK_SIZE) -> Iterator[bytes]` —
генератор непустых кусков из `bytes`, файла (`read`) или итерируемого из bytes;
`None` даёт пустую последовательность.

---

## Модуль `cryptocore.file_io`

Работа с файлами; все ошибки переводятся в `OSError` с понятным сообщением.

| Функция | Описание |
|---|---|
| `read_binary_file(path: str) -> bytes` | читает файл целиком; `OSError` — файла нет, каталог, нет прав |
| `write_binary_file(path: str, data: bytes) -> None` | записывает (перезаписывает) файл; `OSError` — нет прав, нет каталога |
| `write_binary_file_atomic(path: str, data: bytes) -> None` | запись «всё или ничего»: временный файл рядом + `os.replace`; при ошибке прежний файл остаётся нетронутым, временный удаляется |

**Безопасность:** при провале аутентификации CLI использует именно атомарную
запись, поэтому частично расшифрованные данные на диск не попадают.
**Ограничение:** шифрование (не хеширование!) читает файл в память целиком;
размер файла ограничен объёмом оперативной памяти.

---

## Модули командной строки

Эти модули формируют интерфейс `cryptocore`; их функции можно вызывать из кода,
но основной способ использования описан в [USERGUIDE.md](USERGUIDE.md).

### `cryptocore.cli_parser`

| Функция | Назначение |
|---|---|
| `main() -> int` | точка входа; код возврата 0 — успех, 1 — ошибка |
| `build_parser() -> ArgumentParser` | парсер команды шифрования |
| `parse_key(key_text: str) -> bytes` | 32 hex-символа → 16 байт; `ValueError` |
| `parse_iv(iv_text: str) -> bytes` | 32 hex-символа → 16 байт; `ValueError` |
| `parse_nonce(nonce_text: str) -> bytes` | 24 hex-символа → 12 байт; `ValueError` |
| `parse_aad(aad_text: str \| None) -> bytes` | HEX чётной длины (или пусто) → bytes; `ValueError` |
| `is_weak_key(key: bytes) -> bool` | эвристика слабых ключей (одинаковые/последовательные байты) |
| `get_output_path(input_path, decrypt, output_path) -> str` | `<in>.enc` / `<in>.dec` по умолчанию |
| `encrypt_data(data, key, mode, iv) -> bytes` | cbc/cfb/ofb/ctr; `ValueError` для неизвестного режима |
| `decrypt_data(data, key, mode, iv) -> bytes` | обратная операция |
| `run_aead(args, input_data, key, output_path, aad) -> int` | gcm/etm; запись атомарная; `AuthenticationError` при провале |

### `cryptocore.dgst_cli`

`run_dgst(argv) -> int`, `build_dgst_parser()`, `compute_digest(algorithm, input_path) -> str`,
`compute_hmac(algorithm, key, input_path) -> str`, `compute_cmac(key, input_path) -> str`
(все читают файл потоково; путь `-` означает stdin; `OSError` — файл недоступен;
`ValueError` — неверный алгоритм/ключ), `parse_mac_key(key_text, exact_length=None) -> bytes`,
`read_expected_mac(path, digest_size, label) -> str`, `format_line(digest, input_path) -> str`
(формат `HEX  ФАЙЛ`, совместимый с `sha256sum`), `run_mac(args) -> int`,
`write_result(line, output_file)`, `validate_args(parser, args)`.

### `cryptocore.derive_cli`

`run_derive(argv) -> int`, `build_derive_parser()`, `generate_salt() -> bytes`
(16 байт из CSPRNG), `parse_salt_argument(text) -> (bytes, bool)`,
`read_password(args) -> bytearray`, `validate(args)`. Константы:
`DEFAULT_ITERATIONS = 100000`, `DEFAULT_LENGTH = 32`, `SALT_SIZE = 16`.
Буфер пароля (`bytearray`) затирается нулями после использования
(`best effort`: интерпретатор Python может хранить другие копии строки).

---

## Сводная таблица исключений

| Исключение | Когда возникает |
|---|---|
| `TypeError` | аргумент имеет неверный тип (например, `str` вместо `bytes`) |
| `ValueError` | неверная длина ключа/IV/nonce/тега, некорректное дополнение, неверные числовые параметры, неизвестный алгоритм или режим |
| `NonceReuseError` | повторное шифрование `GCM` с тем же явным nonce (подкласс `ValueError`) |
| `AuthenticationError` | тег GCM/ETM не совпал (подмена, неверный ключ или AAD) |
| `CSPRNGError` | недоступен источник случайности |
| `OSError` | ошибки файловой системы (нет файла, нет прав, нет каталога) |
