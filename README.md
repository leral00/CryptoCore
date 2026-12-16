# CryptoCore

Консольный инструмент для шифрования и расшифрования файлов с использованием AES-128 (режимы ECB, CBC, CFB, OFB и CTR), для вычисления хешей файлов (SHA-256 и SHA3-256, реализованы с нуля), для проверки аутентичности и целостности данных с помощью HMAC (RFC 2104) и AES-CMAC (NIST SP 800-38B), для аутентифицированного шифрования (AEAD): AES-GCM (NIST SP 800-38D, реализован с нуля) и Encrypt-then-MAC (AES-CTR + HMAC-SHA256), а также для вывода ключей: PBKDF2-HMAC-SHA256 из пароля (RFC 8018, реализован с нуля) и иерархия ключей из мастер-ключа.

## Документация

- [docs/USERGUIDE.md](docs/USERGUIDE.md) — руководство пользователя CLI (установка, примеры, troubleshooting, безопасность, шпаргалка);
- [docs/API.md](docs/API.md) — справочник по библиотеке (`cryptocore.aes`, `modes`, `hash`, `mac`, `kdf`, `csprng`, `aead`);
- [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) — разработка и тестирование; [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [CHANGELOG.md](CHANGELOG.md).

## Возможности

- AES-128, режимы ECB, CBC, CFB, OFB и CTR;
- PKCS#7 padding для ECB и CBC, без padding для CFB, OFB и CTR;
- автоматическая генерация IV для CBC, CFB, OFB и CTR (хранится в первых 16 байтах файла);
- автоматическая генерация случайного ключа, если `--key` не указан при шифровании;
- собственный CSPRNG-модуль на основе `os.urandom()`;
- предупреждение о слабых ключах;
- команда `dgst`: SHA-256 и SHA3-256, реализованные с нуля (FIPS 180-4 и FIPS 202);
- потоковое хеширование: файлы любого размера и stdin обрабатываются порциями, память не зависит от размера данных;
- HMAC (RFC 2104), реализованный с нуля поверх собственных SHA-256 / SHA3-256: `dgst --hmac --key KEY`;
- ключи HMAC произвольной длины, потоковая обработка файла (постоянная память), проверка `--verify` с кодом возврата 0 / 1;
- бонус: AES-128-CMAC (NIST SP 800-38B): `dgst --cmac --key KEY`;
- аутентифицированное шифрование: `--mode gcm` (AES-GCM, GHASH и GF(2^128) написаны с нуля) и `--mode etm` (Encrypt-then-MAC);
- ассоциированные данные `--aad`, проверка тега до расшифрования, при подмене — код возврата 1 и ни байта открытого текста;
- вывод ключей: `cryptocore derive` (PBKDF2-HMAC-SHA256 с нуля поверх собственного HMAC), соль генерируется через CSPRNG, пароль можно передать аргументом, файлом или переменной окружения;
- иерархия ключей `derive_key(master_key, context, length)` для получения независимых ключей из одного мастер-ключа;
- проверка совместимости с OpenSSL, `sha256sum` и `sha3sum`.

## Требования

- Python 3.9 или новее;
- PyCryptodome;
- pytest;
- OpenSSL для проверки совместимости шифрования;
- `cryptography` (ставится из `requirements-dev.txt`) для сверки GCM с OpenSSL (необязательно, тест пропускается без неё);
- `sha256sum` и `sha3sum` для проверки совместимости хеширования (необязательно, тесты пропускаются без них);
- Git.

## Установка

Откройте терминал в корневой папке проекта.

### 1. Создание виртуального окружения

Windows:

```powershell
python -m venv .venv
.venv\Scripts\activate
```

Linux / macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Установка зависимостей

```bash
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
pip install -e .
```

После установки команда `cryptocore` доступна в терминале. Шаг `pip install -e .` нужен для команды `cryptocore` и для `pytest`; скриптам из `scripts/` он не требуется: они сами добавляют `src` в путь поиска модулей.

## Использование: шифрование

### Шифрование

ECB:

```powershell
cryptocore --algorithm aes --mode ecb --encrypt --key 000102030405060708090a0b0c0d0e0f --input plaintext.txt --output ciphertext.bin
```

CBC:

```powershell
cryptocore --algorithm aes --mode cbc --encrypt --key 000102030405060708090a0b0c0d0e0f --input plaintext.txt --output ciphertext.bin
```

Для режимов CBC, CFB, OFB и CTR IV генерируется автоматически.

### Расшифрование

ECB:

```powershell
cryptocore --algorithm aes --mode ecb --decrypt --key 000102030405060708090a0b0c0d0e0f --input ciphertext.bin --output decrypted.txt
```

Для CBC, CFB, OFB и CTR IV автоматически считывается из первых 16 байт зашифрованного файла:

```powershell
cryptocore --algorithm aes --mode cbc --decrypt --key 000102030405060708090a0b0c0d0e0f --input ciphertext.bin --output decrypted.txt
```

IV можно указать вручную параметром `--iv`:

```powershell
cryptocore --algorithm aes --mode cbc --decrypt --key 000102030405060708090a0b0c0d0e0f --iv 101112131415161718191a1b1c1d1e1f --input ciphertext.bin --output decrypted.txt
```

Для AES-128 ключ должен иметь размер 16 байт, то есть 32 шестнадцатеричных символа.

## Аутентифицированное шифрование: GCM и AAD 

### Зачем нужен AEAD

Обычные режимы (CBC, CTR и т. д.) скрывают содержимое, но не замечают подмены: изменённый шифртекст просто расшифруется в мусор, а в CTR/GCM-подобных режимах злоумышленник может целенаправленно переворачивать биты открытого текста. **AEAD** (Authenticated Encryption with Associated Data) объединяет шифрование и проверку подлинности в одну операцию и даёт два свойства:

- **конфиденциальность** — шифртекст не раскрывает открытый текст;
- **целостность и аутентичность** — любое изменение шифртекста, nonce, тега или **AAD** обнаруживается при расшифровании.

**AAD** (Associated Authenticated Data) — данные, которые не шифруются, но входят в проверку: заголовок, номер сообщения, имя файла, версия формата и т. п. Если AAD при расшифровании не совпадает с AAD при шифровании, проверка не проходит.

### Шифрование и расшифрование GCM

```bash
# шифрование с AAD (AAD задаётся в HEX; без --aad он пустой)
cryptocore --algorithm aes --mode gcm --encrypt --key 00112233445566778899aabbccddeeff --input plaintext.txt --output ciphertext.bin --aad aabbccddeeff

# расшифрование с тем же AAD
cryptocore --algorithm aes --mode gcm --decrypt --key 00112233445566778899aabbccddeeff --input ciphertext.bin --output decrypted.txt --aad aabbccddeeff
# [SUCCESS] Decryption completed successfully

# неверный AAD
cryptocore --algorithm aes --mode gcm --decrypt --key 00112233445566778899aabbccddeeff --input ciphertext.bin --output decrypted.txt --aad deadbeef
# [ERROR] Authentication failed: AAD mismatch or ciphertext tampered   (код возврата 1, decrypted.txt не создаётся)
```

> `--aad` принимает только HEX. Значение вроде `wrongaad123` (не HEX) отклоняется ещё при разборе аргументов: `Ошибка: AAD должен быть строкой HEX чётной длины`, код 1, выходной файл не создаётся. Ошибка `Authentication failed` появляется, когда AAD корректен как HEX, но не совпадает с использованным при шифровании (например, `deadbeef`).

Формат файла GCM:

```text
[12 байт nonce][шифртекст][16 байт тег]
```

- nonce (12 байт) генерируется через CSPRNG для каждого шифрования и записывается в начало файла;
- при расшифровании nonce берётся из первых 12 байт файла либо передаётся через `--nonce` (синоним `--iv`, оставлен для обратной совместимости); тогда файл считается как `шифртекст ∥ тег`;
- `--nonce` при шифровании разрешён **только для GCM** и нужен для воспроизводимых тестов (24 hex-символа); использовать его вне тестов нельзя;
- `--aad` необязателен, пустое значение (`--aad ""`) равно отсутствию параметра; значение должно быть HEX чётной длины, иначе — ошибка формата;
- `--aad` допустим только для `gcm` и `etm`.

### Encrypt-then-MAC (`--mode etm`)

Универсальная композиция AES-CTR + HMAC-SHA256:

```text
K_e = KDF(K, "enc"),   K_m = KDF(K, "mac")        # разделение ключей
C   = AES-CTR(K_e, IV, P)
T   = HMAC-SHA256(K_m, IV ∥ C ∥ AAD ∥ len(AAD))
файл: [16 байт IV][C][32 байта T]
```

KDF — HKDF-Expand-подобная конструкция на HMAC-SHA256 проекта (`aead/etm.py`). В отличие от формулы `MAC(K_m, C ∥ AAD)` из задания, в MAC дополнительно входят IV (иначе его подмена не обнаруживалась бы) и длина AAD (иначе граница между `C` и `AAD` неоднозначна). Тег проверяется до расшифрования, сравнение выполняется за постоянное время.

```bash
cryptocore --algorithm aes --mode etm --encrypt --key 00112233445566778899aabbccddeeff --input plaintext.txt --output ciphertext.bin --aad aabbccddeeff
cryptocore --algorithm aes --mode etm --decrypt --key 00112233445566778899aabbccddeeff --input ciphertext.bin --output decrypted.txt --aad aabbccddeeff
```

### Как устроен GCM (`modes/gcm.py`)

Из PyCryptodome используется только блочная операция AES для одного блока (как в CMAC и других режимах проекта). Остальное написано с нуля:

- `H = E_K(0^128)`, `J0 = nonce ∥ 0x00000001` для 12-байтового nonce; для nonce другой длины `J0 = GHASH(nonce ∥ 0^(s+64) ∥ [len]_64)` (на уровне Python-API; CLI использует 12 байт);
- CTR-шифрование со счётчиком `inc32` (увеличивается только младшие 32 бита блока), начиная с `inc32(J0)`;
- GHASH: умножение в GF(2^128) по модулю `x^128 + x^7 + x^2 + x + 1`. Эталонное побитовое умножение — `mult_gf`; рабочее — через таблицы 16×256, посчитанные один раз для `H` (16 обращений к таблицам и XOR на блок вместо цикла по 128 битам);
- тег `T = E_K(J0) ⊕ GHASH(A ∥ C ∥ длины)`, 16 байт;
- при расшифровании сначала считается и сравнивается тег (за постоянное время), и только после успеха запускается CTR-расшифрование;
- AAD и шифртекст обрабатываются порциями по 64 КиБ; в Python-API `aad` может быть `bytes`, файловым объектом или генератором порций, поэтому AAD может быть больше оперативной памяти.

```python
import os

from cryptocore.modes.gcm import GCM
from cryptocore.aead import AuthenticationError

key = os.urandom(16)                            # AES-128 ключ (16 байт)

gcm = GCM(key)                                  # случайный nonce
data = gcm.encrypt(b"secret", b"header")        # nonce ∥ ciphertext ∥ tag
print(GCM(key).decrypt(data, b"header"))        # b"secret"

try:
    GCM(key).decrypt(data, b"wrong header")     # неверный AAD
except AuthenticationError as error:
    print("Authentication failed:", error)      # данные не возвращаются
```

### Предупреждения

- **Неверный AAD, любой изменённый бит шифртекста, nonce или тега, неверный ключ — катастрофический отказ:** программа завершается с кодом 1, печатает `[ERROR] Authentication failed: ...` и **не выводит расшифрованные данные**. Выходной файл не создаётся (запись идёт через временный файл и выполняется только после успешной проверки); уже существующий файл с тем же именем не изменяется. Частично расшифрованного результата не существует.
- **Нельзя повторно использовать nonce с одним ключом.** Повтор пары (ключ, nonce) в GCM раскрывает XOR открытых текстов и позволяет подделывать теги (восстановление подключа GHASH). Поэтому CLI всегда генерирует новый случайный nonce, а Python-объект `GCM` с явно заданным nonce откажется шифровать второй раз. Для случайного 96-битного nonce NIST рекомендует не более 2^32 сообщений на один ключ.
- Сообщения об ошибке не различают причину (неверный AAD, подмена, неверный ключ) — это намеренно.
- Длина открытого текста в GCM ограничена 2^36 − 32 байтами; файл читается в память целиком, как и в остальных режимах проекта.
- Ключ в командной строке виден в списке процессов и истории оболочки.

## Вывод ключей: команда `derive` (PBKDF2) и иерархия ключей

### Зачем нужен вывод ключей

Пароль человека — это не ключ: он короткий, предсказуемый и не имеет нужной длины. Функция вывода ключей (KDF) превращает пароль в ключ нужной длины и при этом делает перебор паролей дорогим.

- **Растяжение ключа.** PBKDF2 многократно (`c` раз) применяет HMAC. Законный пользователь платит это время один раз при вводе пароля, а злоумышленник — на *каждую* догадку. Чем больше итераций, тем дороже перебор.
- **Соль.** Случайная несекретная строка, подмешиваемая к паролю. Разные соли дают разные ключи для одного и того же пароля, поэтому нельзя заранее посчитать таблицу «пароль → ключ» и нельзя взломать сразу всех пользователей одним перебором. Соль хранится рядом с результатом (она не секретна), но обязана быть **уникальной и случайной** для каждого пароля.
- **Число итераций.** Параметр стоимости. Он должен расти вместе с мощностью оборудования; его сохраняют вместе с солью, чтобы можно было воспроизвести ключ.
- **Длина ключа.** Выход PBKDF2 можно получить любой длины (до `(2^32 − 1) · 32` байт); результат длины `L` — это первые `L` байт общего потока.

### Синтаксис

```text
cryptocore derive (--password PASSWORD | --password-file FILE | --password-env VAR)
                  [--salt HEX] [--iterations N] [--length N]
                  [--algorithm pbkdf2] [--output FILE]
```

| Параметр | Обязателен | Описание |
|---|---|---|
| `--password` | один из трёх | пароль строкой; значения с пробелами и спецсимволами берите в кавычки |
| `--password-file` | один из трёх | прочитать пароль из файла (один завершающий перевод строки отбрасывается); `-` — из stdin |
| `--password-env` | один из трёх | прочитать пароль из переменной окружения |
| `--salt` | нет | соль в HEX; без параметра создаётся случайная соль 16 байт (CSPRNG) |
| `--iterations` | нет | число итераций, по умолчанию 100 000 |
| `--length` | нет | длина ключа в байтах, по умолчанию 32 |
| `--algorithm` | нет | пока только `pbkdf2` (PBKDF2-HMAC-SHA256) |
| `--output` | нет | записать ключ в файл **сырыми байтами** (не HEX); соль в файл не пишется |

Параметры шифрования (`--mode`, `--encrypt`, `--key` …) в `derive` не принимаются.

### Формат вывода

В stdout одной строкой, через пробел: `KEY_HEX SALT_HEX` (оба значения в нижнем регистре).

```bash
cryptocore derive --password "MySecurePassword123!" --salt a1b2c3d4e5f60123456789012345 --iterations 100000 --length 32
# <64 hex-символа ключа> a1b2c3d4e5f60123456789012345
```

Если `--salt` не указан, программа создаёт случайную соль и печатает её во второй колонке — **сохраните её**: без соли ключ не воспроизвести.

```bash
cryptocore derive --password "AnotherPassword" --iterations 500000 --length 16
# <32 hex-символа ключа> <32 hex-символа случайной соли>
```

С `--output` ключ в терминал не выводится: в файл пишутся `LENGTH` сырых байт, а в stdout — одна информационная строка с солью (она нужна для воспроизведения):

```bash
cryptocore derive --password "app_key" --salt fixedappsalt --iterations 10000 --length 32 --output app.key
# [INFO] Key saved to app.key (32 bytes), salt: 666978656461707073616c74
```

Файл создаётся атомарно (через временный файл) и на POSIX-системах получает права `0600`.

### Пароль без раскрытия в командной строке

Аргумент `--password` виден в списке процессов (`ps`) и в истории оболочки. Безопаснее:

```bash
# из переменной окружения
export APP_PASSWORD='correct horse battery staple'
cryptocore derive --password-env APP_PASSWORD --iterations 600000

# из файла с правами 0600
cryptocore derive --password-file ~/.secrets/app.pass --iterations 600000

# из stdin (например, от менеджера секретов)
pass show app | cryptocore derive --password-file - --iterations 600000
```

### Соль: HEX или текст

По заданию соль — HEX-строка. Если значение не является HEX чётной длины (например, `fixedappsalt` из примера задания), оно используется как текст UTF-8, а программа печатает в stderr предупреждение и фактическую соль в HEX. Пустая соль (`--salt ""`) — ошибка. Помните, что `abcd` — это HEX (два байта `ab cd`), а не четыре буквы.

### Проверка по известным значениям

Входы векторов RFC 6070 (`password` / `salt`, 1 и 2 итерации, 20 байт) с **HMAC-SHA256**:

```bash
cryptocore derive --password password --salt 73616c74 --iterations 1 --length 20
# 120fb6cffcf8b32c43e7225256c4f837a86548c9 73616c74
cryptocore derive --password password --salt 73616c74 --iterations 2 --length 20
# ae4d0c95af6b46d32d0adff928f06dd02a303f8e 73616c74
```

> Значения `0c60c80f…` и `ea6c014d…`, которые обычно приводят вместе с этими входами, — это векторы RFC 6070 для PBKDF2 с **HMAC-SHA1**. Для HMAC-SHA256 (этот проект) выход при тех же входах другой; он проверяется против `hashlib`, OpenSSL и значений RFC 7914 (см. [TESTING.md](TESTING.md), раздел 7).

Сверка с OpenSSL (3.x). Нужны `digest:SHA256` (по умолчанию `openssl kdf` берёт SHA-1) и `hexsalt` (параметр `salt` принимает соль как текст); OpenSSL печатает результат заглавными буквами через двоеточия и добавляет пустую строку, поэтому ответ нормализуется:

```bash
cryptocore derive --password test --salt 1234567890abcdef --iterations 1000 --length 32 | cut -d' ' -f1 > my_output.txt
openssl kdf -keylen 32 -kdfopt digest:SHA256 -kdfopt pass:test -kdfopt hexsalt:1234567890abcdef -kdfopt iter:1000 PBKDF2 | tr -d ':' | tr 'A-F' 'a-f' | sed '/^$/d' > openssl_output.txt
diff my_output.txt openssl_output.txt && echo "OK: совпадает с OpenSSL"
```

### Иерархия ключей (`derive_key`)

Один мастер-ключ (например, полученный из пароля через PBKDF2) порождает любое число независимых ключей по назначению. Это формула из задания:

```text
T_i   = HMAC-SHA256(master_key, context ∥ INT_32_BE(i)),   i = 1, 2, ...
ключ  = (T_1 ∥ T_2 ∥ ...)[:length]
```

```python
import os

from cryptocore.kdf import derive_key, pbkdf2_hmac_sha256

# 1. пароль -> мастер-ключ (соль и число итераций храните рядом с данными)
salt = os.urandom(16)
master = pbkdf2_hmac_sha256(b"correct horse battery staple", salt, 600_000, 32)

# 2. мастер-ключ -> ключи по назначению
enc_key = derive_key(master, "encryption", 16)       # для AES-128
mac_key = derive_key(master, "authentication", 32)   # для HMAC
file_key = derive_key(master, "file:report.pdf", 16) # отдельный ключ на файл

assert enc_key != mac_key[:16]
```

- один и тот же `(master_key, context, length)` всегда даёт один и тот же ключ;
- разные контексты дают независимые ключи — компрометация одного не раскрывает другие и мастер-ключ;
- контекст должен однозначно идентифицировать назначение ключа; пустой контекст — ошибка;
- длина — любая: недостающие блоки генерируются счётчиком, результат обрезается; более короткий ключ — префикс более длинного.

> `cryptocore.aead.etm.derive_key` — другая, внутренняя функция режима `etm` (разделение ключей шифрования и MAC). Публичный API иерархии ключей — `cryptocore.kdf.derive_key`.

Получить ключ AES-128 для файла из пароля можно и без Python — выход `derive` подходит как значение `--key`:

```bash
KEY=$(cryptocore derive --password-env APP_PASSWORD --salt 00112233445566778899aabbccddeeff --iterations 600000 --length 16 | cut -d' ' -f1)
cryptocore --algorithm aes --mode gcm --encrypt --key "$KEY" --input secret.txt --output secret.bin
```

### Как устроен PBKDF2 (`kdf/pbkdf2.py`)

```text
DK  = T_1 ∥ T_2 ∥ ... ∥ T_l,    l = ceil(dklen / 32)
T_i = U_1 xor U_2 xor ... xor U_c
U_1 = HMAC(P, S ∥ INT_32_BE(i)),    U_j = HMAC(P, U_{j-1})
```

PRF — HMAC-SHA256 из `mac/hmac.py` (Sprint 5), никаких `hashlib` и `hmac` в коде. Пароль и соль любой длины, выход ровно `dklen` байт.

**Скорость.** Наивный цикл на классе `HMAC` делает три сжатия SHA-256 на итерацию (около 257 мкс, то есть более 4 минут на 1 000 000 итераций). Рабочая реализация считает блоки `K ⊕ ipad` и `K ⊕ opad` один раз (`HMAC.midstates`), и на каждой итерации остаётся ровно два сжатия SHA-256 над фиксированным дополнением. Они выполняются раскрытым в линейный код ядром (`kdf/_sha256_fast.py`; сжатие то же, что в `hash/sha256.py`, код строится при импорте). Результат — около 100 мкс на итерацию: 10 000 итераций ≈ 1 с, 100 000 ≈ 11 с, 1 000 000 ≈ 104 с (таблица замеров — в [TESTING.md](TESTING.md), раздел 7.4). Для проверки в проекте есть и прямолинейная эталонная реализация `pbkdf2_hmac_sha256_reference`; обе сверяются между собой и с `hashlib.pbkdf2_hmac`.

### Рекомендации по безопасности

- **Число итераций.** Чем больше, тем лучше, пока время вывода приемлемо для пользователя. Ориентиры: OWASP (2023) — не менее 600 000 для PBKDF2-HMAC-SHA256; значение по умолчанию 100 000 — разумный минимум, а не рекомендация для долгоживущих данных. Меньше 10 000 — только для тестов (программа предупредит). Реализация на чистом Python примерно в 500 раз медленнее оптимизированной на C: учитывайте это при выборе числа итераций, но атакующий с GPU/ASIC такой медлительности не испытает.
- **Соль.** Случайная (CSPRNG), уникальная для каждого пароля, не короче 16 байт (нижняя граница по RFC 8018 — 8 байт; короче — предупреждение). Соль не секретна: храните её рядом с данными. Никогда не используйте одну соль для всех паролей.
- **Пароль.** Длинная парольная фраза лучше короткого сложного пароля. Не передавайте пароль через `--password` в общих системах: используйте `--password-file` или `--password-env`.
- **Очистка пароля.** После вывода ключа буфер пароля в программе обнуляется (в том числе при ошибке). Это *best effort*: Python не гарантирует отсутствие копий (строки неизменяемы, интерпретатор и аргументы командной строки хранят свои копии), поэтому для настоящей защиты памяти нужен язык с ручным управлением памятью.
- **Ключ в файле.** `--output` пишет сырые байты ключа: ограничьте доступ к файлу (по умолчанию `0600`), не коммитьте его в репозиторий.
- **Не память-тяжёлая функция.** PBKDF2 нагружает только процессор; против GPU-перебора надёжнее scrypt или Argon2. PBKDF2 остаётся стандартом (NIST SP 800-132, RFC 8018) и подходит для вывода ключей шифрования.
- **PBKDF2 — не хранилище паролей «из коробки».** Для проверки паролей храните соль, число итераций и результат и сравнивайте за постоянное время.
- Реализация учебная: не выполняется за постоянное время и на порядки медленнее библиотечной; для реальных систем используйте проверенные библиотеки.

## Генерация ключа (`--key` необязателен при шифровании)

При **шифровании** параметр `--key` можно не указывать. Тогда CryptoCore генерирует случайный 16-байтовый ключ через CSPRNG, выводит его в `stdout` в HEX-формате один раз и шифрует файл этим ключом:

```powershell
cryptocore --algorithm aes --mode ctr --encrypt --input plaintext.txt --output ciphertext.bin
```

```text
[INFO] Generated random key: 1a2b3c4d5e6f7890fedcba9876543210
Готово: ciphertext.bin
```

**Запишите ключ!** Он не сохраняется в выходной файл, и без него данные расшифровать нельзя.

При **расшифровании** `--key` обязателен: без него программа выведет ошибку и завершится с ненулевым кодом.

Если ключ указан вручную, он используется как есть. Если ключ выглядит слабым (все байты одинаковые или идут подряд, например `000102...0f`), в `stderr` выводится предупреждение; шифрование при этом выполняется.

## Хеширование (команда `dgst`)

Команда `dgst` вычисляет хеш файла. Она отделена от шифрования и не принимает его параметры.

```text
cryptocore dgst --algorithm {sha256,sha3-256} --input FILE [--output FILE]
cryptocore dgst --algorithm {sha256,sha3-256} --hmac --key HEX --input FILE [--output FILE | --verify FILE]
cryptocore dgst --cmac --key HEX32 --input FILE [--output FILE | --verify FILE]
```

| Параметр | Обязателен | Описание |
|---|---|---|
| `--algorithm` | да | `sha256` или `sha3-256` |
| `--input` | да | путь к файлу; `-` означает стандартный ввод |
| `--output` | нет | записать результат в файл вместо вывода на экран |
| `--hmac` | нет | вычислить HMAC выбранного `--algorithm` (см. раздел ниже) |
| `--cmac` | нет | вычислить AES-128-CMAC; `--algorithm` не нужен |
| `--key` | с `--hmac` / `--cmac` | ключ в hex; без `--hmac` или `--cmac` не принимается |
| `--verify` | нет | файл с ожидаемым MAC; сравнить, а не печатать |

Параметры `--mode`, `--encrypt`, `--decrypt` и `--iv` в `dgst` не принимаются: при их указании программа завершается с кодом 2 и сообщением `unrecognized arguments`. Параметр `--key` допустим только вместе с `--hmac` или `--cmac`.

### Формат вывода

Как у `sha256sum`: хеш в нижнем регистре, **два пробела**, путь к файлу.

```text
<hex-хеш>  <путь>
```

С `--output` в файл записывается ровно та же строка, что вывелась бы на экран.

### Примеры

Хеш файла:

```powershell
cryptocore dgst --algorithm sha256 --input document.pdf
```

SHA3-256 с записью в файл:

```powershell
cryptocore dgst --algorithm sha3-256 --input backup.tar --output backup.sha3
```

Хеш из stdin (Linux / macOS):

```bash
echo -n "abc" | cryptocore dgst --algorithm sha256 --input -
```

```text
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad  -
```

Хеш пустого файла (SHA-256):

```text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

Сверка с системной утилитой:

```bash
cryptocore dgst --algorithm sha256 --input large_file.iso > my_hash.txt
sha256sum large_file.iso > system_hash.txt
diff my_hash.txt system_hash.txt   # различий быть не должно
```

Для SHA3-256 системная команда: `sha3sum -a 256 FILE`; если в системе нет `sha3sum` с ключом `-a`, подойдёт `openssl dgst -sha3-256 FILE`.

### Ошибки

| Ситуация | Код возврата | Сообщение |
|---|---|---|
| файла нет | 1 | `Входной файл не найден` |
| указан каталог | 1 | `Указан каталог, а не файл` |
| нет прав на чтение | 1 | `Нет доступа к входному файлу` |
| неизвестный алгоритм или лишний аргумент | 2 | сообщение argparse |
| `--hmac` / `--cmac` без `--key`, `--key` / `--verify` без MAC-режима, `--hmac` вместе с `--cmac`, `--verify` вместе с `--output` | 2 | сообщение argparse |
| ключ не в hex-формате, нечётной длины или пустой; для `--cmac` длина не 16 байт | 1 | `Ключ ...` |
| файл `--verify` не найден, пуст или не содержит MAC нужной длины | 1 | `Ошибка: ...` |
| MAC не совпал | 1 | `[ERROR] HMAC verification failed` (в `stderr`) |

### Как устроено хеширование

- Файл читается в бинарном режиме (`rb`) порциями по 8192 байта. Хешер хранит только внутреннее состояние и неполный блок, поэтому память постоянна для любого размера файла.
- Оба алгоритма наследуют общий класс `BlockHash` (`update`, `digest`, `hexdigest`, `padding`, `process_block`, `hash`).
- `digest()` работает на копии состояния, поэтому после него можно продолжать `update()`.
- Результат всегда выводится строкой из строчных hex-символов.

## Аутентификация сообщений: HMAC и AES-CMAC

Хеш защищает от случайных искажений, но злоумышленник, изменивший файл, просто пересчитает хеш. **Код аутентификации сообщения (MAC)** зависит ещё и от секретного ключа: подделать его без ключа нельзя. Он обеспечивает сразу **целостность** (файл не изменён) и **аутентичность** (MAC создал владелец ключа).

### Генерация HMAC

```text
cryptocore dgst --algorithm sha256 --hmac --key 00112233445566778899aabbccddeeff --input message.txt
```

```text
<hex-HMAC>  message.txt
```

- `--key` — hex-строка **любой длины** (от 1 байта); длину ключа программа не ограничивает.
- Формат вывода тот же, что у обычного хеша: MAC, **два пробела**, путь. С `--output FILE` в файл пишется ровно эта строка.
- `--algorithm` задаёт хеш-функцию HMAC: `sha256` (основной режим, RFC 4231) или `sha3-256` (блок 136 байт, как в NIST FIPS 202).
- Вход `-` (stdin) работает так же, как для хеширования.

### Проверка HMAC (`--verify`)

```bash
# 1. сохранить эталонный HMAC
cryptocore dgst --algorithm sha256 --hmac --key 00112233445566778899aabbccddeeff --input file.txt --output file.hmac

# 2. позже проверить
cryptocore dgst --algorithm sha256 --hmac --key 00112233445566778899aabbccddeeff --input file.txt --verify file.hmac
```

```text
[OK] HMAC verification successful          (код возврата 0)
[ERROR] HMAC verification failed           (stderr, код возврата 1)
```

Файл `--verify` разбирается гибко: берётся первое слово первой непустой строки (остальное, то есть имя файла, игнорируется), регистр hex не важен, лишние пробелы и пустые строки допустимы, BOM и UTF-16 (так PowerShell 5.1 пишет `>`) распознаются. Если там нет hex-значения нужной длины (64 символа для SHA-256), программа завершается с кодом 1 и пояснением — это не «MAC не совпал», а ошибка входных данных. Сравнение выполняется за время, не зависящее от позиции первого различия (`constant_time_equal`), чтобы не открывать побочный канал.

Альтернатива без `--verify`:

```bash
cryptocore dgst --algorithm sha256 --hmac --key KEY --input file.txt > computed.txt
diff computed.txt expected.txt
```

Пример обнаружения подмены:

```bash
echo "original content" > file.txt
cryptocore dgst --algorithm sha256 --hmac --key 00112233445566778899aabbccddeeff --input file.txt --output original.hmac
echo "modified content" > file.txt
cryptocore dgst --algorithm sha256 --hmac --key 00112233445566778899aabbccddeeff --input file.txt --verify original.hmac
# [ERROR] HMAC verification failed, код возврата 1
```

Та же ошибка возникает при неверном ключе: по результату невозможно отличить «файл изменён» от «ключ другой», и так задумано.

### Как устроен HMAC

Реализация в `src/cryptocore/mac/hmac.py` написана по RFC 2104 поверх собственного SHA-256 из `hash/sha256.py`:

```text
HMAC(K, m) = H( (K' ⊕ opad) ‖ H( (K' ⊕ ipad) ‖ m ) )
```

- `H` — хеш-функция; размер блока `B` = 64 байта для SHA-256 (136 для SHA3-256);
- `K'` — ключ, приведённый к размеру блока: **длиннее `B` → заменяется на `H(K)`, короче `B` → дополняется нулями справа**, ровно `B` → без изменений;
- `ipad` = `0x36` и `opad` = `0x5c`, каждый повторён `B` раз;
- вычисление потоковое: после `K' ⊕ ipad` в хешер подаются порции файла по 8192 байта (`HMAC.update`), поэтому память постоянна для файла любого размера; `digest()` работает на копии состояния.

### Свойства безопасности HMAC

- **Нет атаки удлинения сообщения.** `SHA256(key ‖ m)` уязвим: зная хеш, можно дописать данные и посчитать хеш продолжения, не зная ключа. Двойное хеширование с разными ключами `ipad`/`opad` это исключает.
- **Стойкость к подделке** сводится к стойкости сжимающей функции хеша как PRF; без ключа найти MAC для нового сообщения практически невозможно, даже при наличии пар «сообщение — MAC».
- **Ключ.** Стойкость ограничена энтропией ключа и длиной выхода (256 бит). Ключ короче 16 байт программа принимает (так требует RFC), но он слабый; рекомендуется случайный ключ не короче 32 байт. Ключи длиннее блока не повышают стойкость: они сжимаются до `H(K)`.
- **Сравнение MAC** должно быть постоянным по времени, иначе по времени ответа можно подбирать MAC побайтно.
- HMAC **не шифрует** данные и **не защищает от повторной отправки** старого сообщения с верным MAC: для этого нужны счётчики или метки времени внутри сообщения.
- Ключ в командной строке виден в списке процессов и истории оболочки; для реальных задач используйте файл ключа или менеджер секретов.

### AES-CMAC

```text
cryptocore dgst --cmac --key 2b7e151628aed2a6abf7158809cf4f3c --input message.bin
cryptocore dgst --cmac --key 2b7e151628aed2a6abf7158809cf4f3c --input message.bin --verify message.cmac
```

Ключ — ровно 16 байт (32 hex-символа), `--algorithm` не нужен, формат вывода и `--verify` те же, что у HMAC (сообщения `[OK] CMAC ...` / `[ERROR] CMAC ...`). Реализация `src/cryptocore/mac/cmac.py` по NIST SP 800-38B:

1. `L = AES_K(0¹²⁸)`;
2. подключи `K1 = double(L)`, `K2 = double(K1)`, где `double` — сдвиг на бит влево с XOR на `0x87`, если старший бит был 1;
3. сообщение режется на блоки по 16 байт, цепочка CBC-MAC с нулевым IV;
4. **последний** блок: полный → XOR с `K1`; неполный или пустое сообщение → дополнение `0x80 00…00` и XOR с `K2`; затем последнее шифрование.

От блочной операции AES используется только шифрование одного блока (PyCryptodome, как и в режимах проекта). Файл обрабатывается потоково, в буфере всегда остаётся последний блок (1–16 байт). CMAC безопасен как MAC для сообщений любой длины (в отличие от «голого» CBC-MAC); разные длины различаются благодаря разным подключам `K1` и `K2`.

## Реализованные алгоритмы и их свойства

### SHA-256 (FIPS 180-4)

- Семейство SHA-2, конструкция Меркла–Дамгора, блок 512 бит, 64 раунда, вывод 256 бит.
- Паддинг: бит `1`, нули до 448 бит по модулю 512, затем 64-битная длина сообщения в битах.
- Начальные значения `H0` и константы `K` вычисляются в коде как дробные части квадратных и кубических корней простых чисел (через целочисленные `isqrt` и кубический корень), а не вставлены таблицей.
- Стойкость: около 2^128 операций для поиска коллизии, около 2^256 для поиска прообраза.
- **Уязвим к атаке удлинения сообщения:** `SHA256(key || message)` нельзя использовать как MAC, для этого нужен HMAC (`dgst --hmac`, см. выше).

### SHA3-256 (FIPS 202)

- Конструкция губки Keccak: перестановка Keccak-f[1600], rate 1088 бит (136 байт), capacity 512 бит, вывод 256 бит.
- Суффикс домена `01`, затем pad10*1: байты `0x06 ... 0x80` (или один `0x86`, если остаётся 1 байт).
- Константы раундов вычисляются через LFSR из FIPS 202, а не заданы таблицей.
- Тот же уровень стойкости (около 2^128 против коллизий), но не уязвим к атаке удлинения сообщения, и устроен иначе, чем SHA-2, что полезно как независимая альтернатива.

### Общие замечания

- Хеш защищает **целостность** только если сам хеш получен по доверенному каналу. Без ключа он не обеспечивает аутентичность (для этого HMAC / CMAC, см. выше, или подпись).
- Простые хеши не подходят для хранения паролей: нужна функция с настраиваемой стоимостью (PBKDF2, scrypt, Argon2).
- Реализации учебные: они не выполняются за постоянное время и на порядки медленнее `hashlib`. Для реальных задач используйте проверенные библиотеки.

## Безопасность CSPRNG

Модуль `src/cryptocore/csprng.py` содержит функцию `generate_random_bytes(num_bytes: int) -> bytes`.

- Источник случайности: `os.urandom()` (`getrandom()` / `/dev/urandom` в Linux и macOS, `BCryptGenRandom` в Windows).
- Модуль `random` **не используется**: его выход предсказуем.
- Функция применяется для генерации ключа (если `--key` не указан) и **всех** IV.
- При сбое источника случайности выбрасывается `CSPRNGError`, программа завершается с ошибкой и не использует слабую случайность.
- Некорректный аргумент (`num_bytes <= 0`, не `int`) приводит к `ValueError`.
- 16 байт = 128 бит энтропии: вероятность совпадения двух ключей пренебрежимо мала.

## Статистическое тестирование (NIST STS)

Подробная инструкция и шаблон отчёта в [TESTING.md](TESTING.md). Кратко:

```powershell
python scripts/generate_nist_data.py 10 nist_test_data.bin
```

Полученный файл подаётся на вход NIST Statistical Test Suite (`./assess 1000000`).

## Работа с IV

Для CBC, CFB, OFB и CTR при шифровании IV (16 байт) генерируется через `cryptocore.csprng.generate_random_bytes()` и записывается в начало файла:

```text
[16 байт IV][зашифрованные данные]
```

При расшифровании IV можно получить из первых 16 байт входного файла или передать через `--iv` (тогда файл целиком считается шифртекстом). Параметр `--iv` при шифровании запрещён (кроме `--mode gcm`, где он называется `--nonce`; см. раздел про GCM).

## Padding

Для ECB и CBC используется PKCS#7. Для CFB, OFB и CTR padding нет, поэтому размер данных сохраняется.

## Проверка совместимости с OpenSSL

> GCM: утилита `openssl enc` не поддерживает AEAD-режимы (`enc: AEAD ciphers not supported`), поэтому совместимость GCM проверяется в `tests/unit/test_gcm.py` тремя способами: векторами NIST, сверкой с `AES.MODE_GCM` из PyCryptodome и сверкой с OpenSSL через библиотеку `cryptography` (она вызывает реализацию GCM из самого OpenSSL; тест `test_matches_openssl_via_cryptography` пропускается, если библиотеки нет).

Автоматически:

```bash
pytest -q tests/integration/test_openssl.py tests/integration/test_openssl_modes.py
```

Тесты проверяют оба направления: CryptoCore → OpenSSL и OpenSSL → CryptoCore, для ECB, CBC, CFB, OFB и CTR. Успех — совпадение расшифрованного файла с исходным.

### Вручную: CryptoCore → OpenSSL (CBC)

```powershell
python -m cryptocore.cli_parser `
    --algorithm aes `
    --mode cbc `
    --encrypt `
    --key 000102030405060708090a0b0c0d0e0f `
    --input plaintext.bin `
    --output cipher.bin
```

`cipher.bin` содержит IV и шифртекст. Извлеките IV и расшифруйте через OpenSSL (PowerShell):

```powershell
$data = [System.IO.File]::ReadAllBytes("cipher.bin")
[System.IO.File]::WriteAllBytes("ciphertext_only.bin", $data[16..($data.Length - 1)])
$iv = -join ($data[0..15] | ForEach-Object { $_.ToString("x2") })

openssl enc -aes-128-cbc -d `
    -K 000102030405060708090a0b0c0d0e0f `
    -iv $iv `
    -in ciphertext_only.bin `
    -out decrypted.bin
```

`decrypted.bin` должен совпасть с `plaintext.bin`. Для остальных режимов меняется только `-aes-128-cfb`, `-aes-128-ofb`, `-aes-128-ctr` (padding не используется).

### Вручную: OpenSSL → CryptoCore (CBC)

```powershell
openssl enc -aes-128-cbc `
    -K 000102030405060708090a0b0c0d0e0f `
    -iv 101112131415161718191a1b1c1d1e1f `
    -in plaintext.bin `
    -out openssl_cipher.bin

python -m cryptocore.cli_parser `
    --algorithm aes `
    --mode cbc `
    --decrypt `
    --key 000102030405060708090a0b0c0d0e0f `
    --iv 101112131415161718191a1b1c1d1e1f `
    --input openssl_cipher.bin `
    --output decrypted.bin
```

### Вручную: ECB

```powershell
python -m cryptocore.cli_parser `
    --algorithm aes `
    --mode ecb `
    --encrypt `
    --key 000102030405060708090a0b0c0d0e0f `
    --input plaintext.bin `
    --output cipher.bin

openssl enc -aes-128-ecb -d `
    -K 000102030405060708090a0b0c0d0e0f `
    -in cipher.bin `
    -out decrypted.bin
```

В bash вместо обратного апострофа в конце строки ставится `\`.

## Проверка полного цикла

```powershell
cryptocore --algorithm aes --mode cbc --encrypt --key 000102030405060708090a0b0c0d0e0f --input plaintext.txt --output ciphertext.bin
cryptocore --algorithm aes --mode cbc --decrypt --key 000102030405060708090a0b0c0d0e0f --input ciphertext.bin --output decrypted.txt
fc.exe /b plaintext.txt decrypted.txt
```

(в Linux / macOS сравнение: `cmp plaintext.txt decrypted.txt`).

## Запуск тестов

Установите зависимости: `pip install -r requirements-dev.txt` (команда `pip install -e .` не обязательна: `tests/conftest.py` сам добавляет `src` в путь поиска).

Весь набор одной командой: `python tests/run_tests.py` (или `make test`). Отдельные наборы: `python tests/run_tests.py unit|integration|vectors|performance`.

| Что проверяем | Команда |
|---|---|
| все тесты | `python tests/run_tests.py` или `pytest -q` |
| известные ответы NIST/RFC | `pytest -q tests/vectors` |
| негативные тесты CLI | `pytest -q tests/integration/test_cli_negative.py` |
| совместимость с системными утилитами | `pytest -q tests/integration/test_interop_system_tools.py` |
| бенчмарки | `pytest -q -s tests/performance` |
| файл больше 1 ГБ | `CRYPTOCORE_LARGE_TESTS=1 pytest -q tests/integration/test_large_files.py` |
| ECB | `pytest -q tests/unit/test_ecb.py` |
| CBC, CFB, OFB, CTR | `pytest -q tests/unit/test_modes.py` |
| CLI шифрования | `pytest -q tests/integration/test_cli.py` |
| CSPRNG | `pytest -q tests/unit/test_csprng.py` |
| совместимость с OpenSSL | `pytest -q tests/integration/test_openssl.py tests/integration/test_openssl_modes.py` |
| SHA-256 (векторы NIST, границы паддинга, чанки; тест на 1 ГБ по запросу) | `pytest -q tests/unit/test_sha256.py` |
| SHA3-256 | `pytest -q tests/unit/test_sha3_256.py` |
| команда `dgst` (формат, stdin, ошибки, `sha256sum`/`sha3sum`) | `pytest -q tests/integration/test_dgst_cli.py` |
| лавинный эффект | `pytest -q tests/unit/test_hash_avalanche.py` |
| HMAC: векторы RFC 4231, размеры ключей, потоковость, память | `pytest -q tests/unit/test_hmac_vectors.py` |
| `dgst --hmac` / `--cmac` / `--verify` (подмена файла и ключа, пустой файл, формат файла MAC) | `pytest -q tests/integration/test_hmac_cli.py` |
| AES-CMAC (векторы NIST SP 800-38B) | `pytest -q tests/unit/test_cmac.py` |
| GCM: векторы NIST, GF(2^128), длины AAD/сообщения, nonce, AAD порциями, сверка с PyCryptodome и OpenSSL | `pytest -q tests/unit/test_gcm.py` |
| подмена AAD / шифртекста / тега, Encrypt-then-MAC | `pytest -q tests/unit/test_gcm_security.py` |
| CLI `--mode gcm` / `etm`, `--aad`, отсутствие выходного файла при ошибке | `pytest -q tests/integration/test_gcm_cli.py` |
| PBKDF2: входы RFC 6070 для SHA-256, RFC 7914, длины 1–100, любые длины пароля/соли, сверка с `hashlib` и OpenSSL | `pytest -q tests/unit/test_pbkdf2.py` |
| иерархия ключей `derive_key`: детерминированность, разделение контекстов, длины | `pytest -q tests/unit/test_hkdf.py` |
| CLI `derive`: формат `KEY SALT`, соль, `--output`, пароль из файла/окружения, ошибки, очистка пароля | `pytest -q tests/integration/test_derive_cli.py` |

Тесты совместимости с `sha256sum` и `sha3sum` пропускаются, если утилиты не установлены (например, в Windows). Для полной проверки TEST-3 запустите их в Linux, macOS или WSL.

### HMAC на большом файле (TEST-7)

```powershell
python scripts/large_file_hmac_test.py --size-mb 2
python scripts/large_file_hmac_test.py --size-mb 1100 --no-memory-trace
```

Скрипт создаёт файл из случайных данных, считает HMAC реализацией проекта порциями, сверяет его с `hmac` + `hashlib`. Первый запуск дополнительно измеряет пик памяти (`tracemalloc`): он не зависит от размера файла (около 27 КиБ), но `tracemalloc` замедляет чистый Python в десятки раз, поэтому для больших файлов (больше доступной памяти) используйте `--no-memory-trace`. Скорость без трассировки около 0,25 МБ/с, файл 1 ГБ считается более часа.

### Тест на файле больше 1 ГБ (TEST-4)

```bash
python scripts/large_file_test.py --algorithm sha256 --size-mb 1100
python scripts/large_file_test.py --algorithm sha3-256 --size-mb 1100
```

Скрипт создаёт временный файл на 1100 МБ, считает эталон через `hashlib` и сравнивает с результатом проекта. Чистый Python работает медленно: прогон на SHA-256 занимает больше часа, и нужно около 1.1 ГБ свободного места.

Результаты прогонов (SHA-256, Windows, Python из `.venv`):

| Размер файла | Время, с | Скорость, МБ/с | Эталон `hashlib` совпал с результатом |
|---|---|---|---|
| 10 МБ | 37,0 | 0,27 | да |
| 1100 МБ (1 153 433 600 байт, 1.07 ГиБ) | 4718,6 (около 79 минут) | 0,23 | да |

Полный вывод скрипта приведён в [TESTING.md](TESTING.md), раздел 4.3. Для SHA3-256 файл больше 1 ГБ отдельно не прогонялся: чтение порциями общее для обоих алгоритмов, а границы блоков SHA3-256 покрыты тестами.

Тест pytest `test_hash_stream_processes_file_larger_than_1gb` делает то же самое с классом `SHA256` проекта и по умолчанию пропускается; запуск:

```powershell
$env:CRYPTOCORE_RUN_LARGE_HASH_TEST="1"
pytest -q tests/unit/test_sha256.py
```

### Время PBKDF2 (TEST-8)

```bash
python scripts/benchmark_pbkdf2.py                         # 10 000, 100 000, 1 000 000 итераций
python scripts/benchmark_pbkdf2.py --iterations 10000 100000
```

Скрипт сверяет результат с `hashlib.pbkdf2_hmac` и печатает таблицу; полученные значения и условия замера — в [TESTING.md](TESTING.md), раздел 7.4. Для проверки по RFC 7914 с 80 000 итераций (около 17 с): `CRYPTOCORE_RUN_SLOW_KDF_TESTS=1 pytest -q tests/unit/test_pbkdf2.py`.

### Производительность (TEST-6)

```bash
python scripts/benchmark_hash.py --sizes 1 5 10
```

Скрипт выводит таблицу сравнения со стандартным `hashlib`. Результат прогона (Windows, Python из `.venv`):

| Алгоритм | Размер, МБ | CryptoCore, с | CryptoCore, МБ/с | hashlib, с | Медленнее в |
|---|---|---|---|---|---|
| sha256 | 1 | 3.96 | 0.25 | 0.0010 | 3,889x |
| sha256 | 5 | 19.71 | 0.25 | 0.0039 | 5,055x |
| sha256 | 10 | 35.53 | 0.28 | 0.0072 | 4,909x |
| sha3-256 | 1 | 2.69 | 0.37 | 0.0029 | 934x |
| sha3-256 | 5 | 13.12 | 0.38 | 0.0144 | 910x |
| sha3-256 | 10 | 26.87 | 0.37 | 0.0287 | 937x |

Реализации на чистом Python держат около 0,25–0,28 МБ/с (SHA-256) и 0,37 МБ/с (SHA3-256) и на три-четыре порядка медленнее `hashlib`. Время растёт линейно с размером данных. Сравнение сделано с `hashlib`, а не с `sha256sum`.

## Обработка ошибок

Программа проверяет входные параметры. Например, ключ неверной длины:

```powershell
cryptocore --algorithm aes --mode ecb --encrypt --key 1234 --input plaintext.txt
```

завершится ошибкой с сообщением о размере ключа. Ошибкой также являются одновременные `--encrypt` и `--decrypt`, расшифрование без `--key` и `--iv` при шифровании.

## Структура проекта

```text
CryptoCore/
├── src/
│   └── cryptocore/
│       ├── __init__.py
│       ├── aes.py
│       ├── cli_parser.py
│       ├── dgst_cli.py
│       ├── derive_cli.py
│       ├── csprng.py
│       ├── file_io.py
│       ├── aead/
│       │   ├── __init__.py
│       │   ├── errors.py
│       │   ├── utils.py
│       │   └── etm.py
│       ├── kdf/
│       │   ├── __init__.py
│       │   ├── pbkdf2.py
│       │   ├── hkdf.py
│       │   └── _sha256_fast.py
│       ├── mac/
│       │   ├── __init__.py
│       │   ├── hmac.py
│       │   └── cmac.py
│       ├── hash/
│       │   ├── __init__.py
│       │   ├── base.py
│       │   ├── sha256.py
│       │   └── sha3_256.py
│       └── modes/
│           ├── __init__.py
│           ├── ecb.py
│           ├── cbc.py
│           ├── cfb.py
│           ├── ofb.py
│           ├── ctr.py
│           └── gcm.py
├── docs/
│   ├── API.md
│   ├── USERGUIDE.md
│   ├── DEVELOPMENT.md
│   └── examples/
├── scripts/
│   ├── generate_nist_data.py
│   ├── benchmark_aes.py
│   ├── benchmark_hash.py
│   ├── benchmark_pbkdf2.py
│   ├── large_file_test.py
│   └── large_file_hmac_test.py
├── tests/
│   ├── run_tests.py          # единый запуск всего набора
│   ├── conftest.py
│   ├── cli_helpers.py
│   ├── unit/                 # модульные тесты по модулям (aes, ecb, modes, gcm, etm, hmac, cmac, sha256, sha3_256, pbkdf2, hkdf, csprng, file_io, …)
│   ├── integration/          # CLI, сквозные сценарии, OpenSSL и системные утилиты, большие файлы
│   ├── vectors/              # известные ответы NIST / RFC (kat_vectors.json)
│   └── performance/          # лёгкие бенчмарки
├── .gitignore
├── CHANGELOG.md
├── CONTRIBUTING.md
├── SECURITY.md
├── TESTING.md
├── Makefile
├── pyproject.toml
├── requirements.txt
├── requirements-dev.txt
├── requirements-lock.txt
└── README.md
```

## Назначение основных файлов

- `cli_parser.py` — аргументы командной строки; передаёт `dgst` в `dgst_cli.py`;
- `dgst_cli.py` — команда `dgst`: разбор аргументов, чтение файла или stdin, вывод хеша, HMAC / CMAC и `--verify`;
- `derive_cli.py` — команда `derive`: разбор аргументов, источники пароля, соль, вывод `KEY_HEX SALT_HEX` или запись в файл;
- `csprng.py` — `generate_random_bytes` на основе `os.urandom`;
- `file_io.py` — чтение и запись файлов;
- `hash/__init__.py` — реестр алгоритмов, `new_hasher`, `hash_stream`, `CHUNK_SIZE`;
- `hash/base.py` — общий класс `BlockHash` (буферизация, паддинг, `digest`, `hexdigest`);
- `hash/sha256.py` — SHA-256 с нуля;
- `hash/sha3_256.py` — SHA3-256 (Keccak-f[1600]) с нуля;
- `mac/hmac.py` — HMAC (RFC 2104) с нуля, `constant_time_equal`;
- `mac/cmac.py` — AES-128-CMAC (NIST SP 800-38B), бонус;
- `modes/ecb.py`, `cbc.py`, `cfb.py`, `ofb.py`, `ctr.py` — режимы AES;
- `modes/gcm.py` — AES-GCM (SP 800-38D) с нуля: GHASH, GF(2^128), inc32, потоковый AAD;
- `kdf/pbkdf2.py` — PBKDF2-HMAC-SHA256 (RFC 8018) с нуля поверх `mac/hmac.py`; `kdf/_sha256_fast.py` — быстрое ядро цикла итераций; `kdf/hkdf.py` — иерархия ключей `derive_key`;
- `aead/etm.py` — Encrypt-then-MAC (AES-CTR + HMAC-SHA256, разделение ключей через KDF);
- `aead/errors.py` — `AuthenticationError`, `NonceReuseError`; `aead/utils.py` — подача AAD порциями;
- `file_io.py` дополнен `write_binary_file_atomic` (запись «всё или ничего» для AEAD);
- `scripts/generate_nist_data.py` — данные для NIST STS;
- `scripts/benchmark_hash.py` — сравнение скорости с `hashlib` (TEST-6);
- `scripts/large_file_test.py` — тест на файле больше 1 ГБ (TEST-4);
- `scripts/large_file_hmac_test.py` — HMAC на большом файле и пик памяти (TEST-7);
- `scripts/benchmark_pbkdf2.py` — время PBKDF2 при 10 000 / 100 000 / 1 000 000 итераций (Sprint 7, TEST-8);
- `tests/unit/test_sha256.py`, `test_sha3_256.py` — тесты векторов NIST и границ паддинга (TEST-1, TEST-2);
- `tests/integration/test_dgst_cli.py` — тесты CLI и совместимости с системными утилитами (TEST-3);
- `tests/unit/test_hash_avalanche.py` — тесты лавинного эффекта (TEST-5);
- `tests/unit/test_hmac_vectors.py`, `tests/integration/test_hmac_cli.py`, `tests/unit/test_cmac.py` — тесты HMAC / CMAC (Sprint 5: TEST-1 … TEST-8);
- `tests/unit/test_gcm.py`, `test_gcm_security.py`, `tests/integration/test_gcm_cli.py` — тесты AEAD (Sprint 6: TEST-1 … TEST-9);
- `tests/unit/test_pbkdf2.py`, `test_hkdf.py`, `tests/integration/test_derive_cli.py` — тесты вывода ключей (Sprint 7: TEST-1 … TEST-8);
- `aes.py` — блок AES (единственная точка зависимости от PyCryptodome);
- Sprint 8: `tests/vectors/` (известные ответы), `tests/unit/test_aes.py`, `test_etm.py`, `test_file_io.py`, `test_negative_inputs.py`, `test_memory_safety.py`, `test_docs_and_metadata.py`, `tests/integration/test_cli_roundtrip_modes.py`, `test_cli_negative.py`, `test_interop_system_tools.py`, `test_large_files.py`, `tests/performance/`; `scripts/benchmark_aes.py`;
- остальные тесты относятся к шифрованию (ECB, режимы, CLI, CSPRNG, OpenSSL);
- `TESTING.md` — инструкция и результаты NIST STS;
- `docs/API.md`, `docs/USERGUIDE.md`, `docs/DEVELOPMENT.md` — документация (Sprint 8); `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`;
- `pyproject.toml` — сборка и установка;
- `requirements.txt`, `requirements-dev.txt` — зависимости.

## Зависимости

- `pycryptodome` — шифрование AES (блочная операция для CMAC и GCM; в тестах `AES.MODE_GCM` служит эталоном);
- `pytest` — тесты;
- `cryptography` — только в тестах: эталон GCM на базе OpenSSL (необязательно);
- OpenSSL — проверка совместимости шифрования;
- `sha256sum`, `sha3sum` — проверка совместимости хеширования (необязательно).

Хеш-функции, HMAC, GCM (GHASH, GF(2^128), CTR со счётчиком inc32), Encrypt-then-MAC, PBKDF2 и иерархия ключей написаны без внешних библиотек; `hashlib` и стандартный `hmac` используются только в тестах и скриптах как эталон.

## Лицензия

Проект распространяется под лицензией MIT.
