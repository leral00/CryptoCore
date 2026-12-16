# CryptoCore: руководство пользователя

Версия документа: **1.8.0**. Руководство для тех, кто работает с консольной
утилитой `cryptocore`. Описание программного интерфейса — в [API.md](API.md).

> **Важно.** CryptoCore — учебный проект: алгоритмы реализованы для обучения,
> проверены по официальным тестовым векторам, но проект не проходил независимый
> аудит. Для защиты по-настоящему ценных данных используйте проверенные
> инструменты (OpenSSL, GnuPG, age).

## Содержание

1. [Что умеет утилита](#что-умеет-утилита)
2. [Установка](#установка)
3. [Быстрый старт](#быстрый-старт)
4. [Шифрование и расшифрование файлов](#шифрование-и-расшифрование-файлов)
5. [GCM, Encrypt-then-MAC и ассоциированные данные (AAD)](#gcm-encrypt-then-mac-и-ассоциированные-данные-aad)
6. [Хеширование и проверка файлов](#хеширование-и-проверка-файлов)
7. [HMAC и CMAC: генерация и проверка](#hmac-и-cmac-генерация-и-проверка)
8. [Вывод ключа из пароля](#вывод-ключа-из-пароля)
9. [Устранение неполадок](#устранение-неполадок)
10. [Рекомендации по безопасности](#рекомендации-по-безопасности)
11. [Краткая шпаргалка](#краткая-шпаргалка)
12. [Сравнение с OpenSSL и GPG](#сравнение-с-openssl-и-gpg)

---

## Что умеет утилита

| Задача | Команда |
|---|---|
| Шифрование/расшифрование файла (AES-128: ECB, CBC, CFB, OFB, CTR) | `cryptocore --algorithm aes --mode … --encrypt/--decrypt` |
| Аутентифицированное шифрование (GCM, Encrypt-then-MAC), AAD | `--mode gcm` / `--mode etm`, `--aad` |
| Хеш файла (SHA-256, SHA3-256) | `cryptocore dgst --algorithm …` |
| HMAC и AES-CMAC, проверка `--verify` | `cryptocore dgst --hmac/--cmac --key …` |
| Ключ из пароля (PBKDF2-HMAC-SHA256) | `cryptocore derive --password …` |

Коды возврата: **0** — успех; **1** — любая ошибка, в том числе провал проверки
подлинности (подмена данных, неверный ключ или AAD, несовпадение HMAC). Ошибки
печатаются в `stderr`, результаты — в `stdout`.

## Установка

Требуется Python **3.9 или новее** и пакет `pycryptodome`.

### Linux (Debian/Ubuntu)

```bash
sudo apt install python3 python3-venv python3-pip git
git clone <адрес-репозитория> CryptoCore && cd CryptoCore
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

### macOS

```bash
brew install python git            # если Python ещё не установлен
git clone <адрес-репозитория> CryptoCore && cd CryptoCore
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

### Windows (PowerShell)

```powershell
git clone <адрес-репозитория> CryptoCore; cd CryptoCore
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
```

### Проверка установки

```bash
cryptocore --help
cryptocore dgst --algorithm sha256 --input README.md
```

Если команда `cryptocore` не найдена, запускайте модуль напрямую:
`python -m cryptocore.cli_parser …` (при этом `src` должен быть в `PYTHONPATH`,
либо выполните `pip install -e .`).

Для воспроизводимой установки с точными версиями зависимостей используйте
`pip install -r requirements-lock.txt`. Для запуска тестов:
`pip install -r requirements-dev.txt`.

## Быстрый старт

В примерах ниже используется ключ-образец. **Не используйте его для реальных данных**,
а генерируйте свой (`python -c "import os; print(os.urandom(16).hex())"`).

```bash
KEY=3a9f1c7e5b2d8046a1c3e9f07b5d2c84

echo "секретное сообщение" > note.txt
cryptocore --algorithm aes --mode gcm --encrypt --key $KEY --input note.txt --output note.enc
cryptocore --algorithm aes --mode gcm --decrypt --key $KEY --input note.enc --output note.dec
diff note.txt note.dec && echo "совпадает"
```

## Шифрование и расшифрование файлов

Ключ AES-128 задаётся **32 шестнадцатеричными символами** (16 байт).

### Режимы

| Режим | Назначение | IV/nonce | Целостность |
|---|---|---|---|
| `gcm` | **рекомендуется**: шифрование + проверка подлинности | nonce 12 байт, создаётся автоматически | да (тег 16 байт) |
| `etm` | шифрование AES-CTR + HMAC-SHA256 | IV 16 байт, автоматически | да (тег 32 байта) |
| `ctr`, `cfb`, `ofb` | потоковое шифрование без проверки подлинности | IV 16 байт, автоматически | нет |
| `cbc` | блочное шифрование, дополнение PKCS#7 | IV 16 байт, автоматически | нет |
| `ecb` | только тесты и демонстрации | нет | нет |

### Шифрование AES-128 в режиме CBC

```bash
cryptocore --algorithm aes --mode cbc --encrypt \
  --key 3a9f1c7e5b2d8046a1c3e9f07b5d2c84 \
  --input secret.txt \
  --output secret.enc
```

IV генерируется автоматически и записывается в первые 16 байт файла
`secret.enc`. Передавать `--iv` при шифровании **нельзя**.

### Расшифрование

```bash
cryptocore --algorithm aes --mode cbc --decrypt \
  --key 3a9f1c7e5b2d8046a1c3e9f07b5d2c84 \
  --input secret.enc \
  --output secret.txt
```

IV читается из начала файла. Если IV хранится отдельно (например, файл получен из
OpenSSL без IV в начале), его можно задать параметром `--iv`
(32 hex-символа) — тогда весь файл считается шифртекстом.

### Остальные режимы

Меняйте только `--mode`:

```bash
for mode in ecb cbc cfb ofb ctr gcm etm; do
  cryptocore --algorithm aes --mode $mode --encrypt --key $KEY --input secret.txt --output secret.$mode
  cryptocore --algorithm aes --mode $mode --decrypt --key $KEY --input secret.$mode --output check.$mode
  cmp secret.txt check.$mode && echo "$mode: OK"
done
```

### Форматы файлов

| Режим | Содержимое выходного файла |
|---|---|
| `ecb` | шифртекст (с PKCS#7) |
| `cbc`, `cfb`, `ofb`, `ctr` | `IV (16 байт)` ‖ шифртекст |
| `gcm` | `nonce (12 байт)` ‖ шифртекст ‖ `тег (16 байт)` |
| `etm` | `IV (16 байт)` ‖ шифртекст ‖ `тег (32 байта)` |

### Имена файлов по умолчанию

Если `--output` не указан, результат записывается в `<вход>.enc` при шифровании и
`<вход>.dec` при расшифровании.

### Автоматическая генерация ключа

При **шифровании** `--key` можно опустить: утилита создаст случайный ключ и один
раз выведет его в `stdout`:

```bash
cryptocore --algorithm aes --mode ctr --encrypt --input secret.txt --output secret.enc
# [INFO] Generated random key: d4e7251133de9e54289bc4a6ef020f69
```

**Запишите ключ**: он не сохраняется в файле, без него данные не расшифровать.
При расшифровании `--key` обязателен.

## GCM, Encrypt-then-MAC и ассоциированные данные (AAD)

GCM и ETM защищают не только от чтения, но и от **подмены**. Дополнительно можно
привязать шифртекст к «ассоциированным данным» (AAD): версия формата, имя
таблицы, идентификатор получателя. AAD не шифруются и не хранятся в файле, но
участвуют в проверке: при расшифровании нужно указать **тот же** AAD.

`--aad` задаётся в **HEX**. Чтобы закодировать текст:

```bash
AAD=$(printf 'database_version_3.2' | xxd -p -c 256)
# либо без xxd:  python3 -c "print('database_version_3.2'.encode().hex())"
```

### Шифрование с AAD

```bash
cryptocore --algorithm aes --mode gcm --encrypt \
  --key 3a9f1c7e5b2d8046a1c3e9f07b5d2c84 \
  --input database.sql \
  --output database.enc \
  --aad $AAD
```

### Расшифрование (проверка выполняется автоматически)

```bash
cryptocore --algorithm aes --mode gcm --decrypt \
  --key 3a9f1c7e5b2d8046a1c3e9f07b5d2c84 \
  --input database.enc \
  --output database_decrypted.sql \
  --aad $AAD
# [SUCCESS] Decryption completed successfully
```

**Если AAD не совпадает, ключ неверный или файл изменён, утилита завершится с
кодом 1 и не создаст выходной файл** (уже существующий файл с тем же именем не
изменяется):

```text
[ERROR] Authentication failed: AAD mismatch or ciphertext tampered
```

Тот же интерфейс у `--mode etm`. Параметр `--aad` недопустим для режимов, кроме
`gcm` и `etm`.

## Хеширование и проверка файлов

```bash
cryptocore dgst --algorithm sha256 --input file.iso
# 5891b5b5…be03  file.iso
cryptocore dgst --algorithm sha3-256 --input file.iso --output file.sha3
```

Формат вывода — `HEX  ИМЯ_ФАЙЛА`, как у `sha256sum`. Файлы любого размера
обрабатываются потоково (память не растёт); `--input -` читает данные из stdin.

### Проверка файла по сохранённому хешу

```bash
cryptocore dgst --algorithm sha256 --input file.iso --output file.sha256
sha256sum -c file.sha256               # внешняя проверка
cryptocore dgst --algorithm sha256 --input file.iso | diff - file.sha256 && echo "не изменён"
```

Для проверки подлинности (а не только целостности) используйте HMAC.

## HMAC и CMAC: генерация и проверка

### HMAC

```bash
KEY_HEX=000102030405060708090a0b0c0d0e0f1011121314151617    # ключ любой длины, HEX
cryptocore dgst --algorithm sha256 --hmac --key $KEY_HEX --input message.bin --output message.hmac
```

Проверка:

```bash
cryptocore dgst --algorithm sha256 --hmac --key $KEY_HEX --input message.bin --verify message.hmac
# [OK] HMAC verification successful        (код 0)
# [ERROR] HMAC verification failed         (код 1; файл или ключ не совпали)
```

Файл `--verify` может быть в формате вывода `dgst` (`HEX  имя`) или содержать
один HEX-токен. Параметры `--verify` и `--output` совместно не используются.

### AES-CMAC

```bash
cryptocore dgst --cmac --key 3a9f1c7e5b2d8046a1c3e9f07b5d2c84 --input message.bin --output message.cmac
cryptocore dgst --cmac --key 3a9f1c7e5b2d8046a1c3e9f07b5d2c84 --input message.bin --verify message.cmac
```

Для CMAC ключ — ровно 16 байт (32 hex-символа).

## Вывод ключа из пароля

PBKDF2-HMAC-SHA256: пароль + соль → ключ. Вывод — одна строка `KEY_HEX SALT_HEX`.

```bash
cryptocore derive --password "correct horse battery staple" --iterations 600000 --length 16
# 9c1b…  d41d8cd9…    (ключ и случайная соль)
```

Чтобы получить тот же ключ позже, передайте сохранённую соль:

```bash
cryptocore derive --password "correct horse battery staple" \
  --salt d41d8cd98f00b204e9800998ecf8427e --iterations 600000 --length 16
```

Источники пароля (выберите **один**):

| Параметр | Описание | Безопасность |
|---|---|---|
| `--password TEXT` | пароль в командной строке | пароль виден в списке процессов и истории оболочки |
| `--password-file FILE` | прочитать из файла (`-` — из stdin) | лучше; ограничьте права файла (`chmod 600`) |
| `--password-env VAR` | прочитать из переменной окружения | лучше, чем аргумент |

Другие параметры: `--iterations` (по умолчанию 100000), `--length` (по умолчанию
32 байта), `--salt` (HEX; если не задана — случайная 16 байт), `--output FILE`
(записать **сырой** ключ в файл, а соль показать на экране).

### Полный сценарий: пароль → ключ → шифрование

```bash
read -rs -p "Пароль: " PW; echo
export CC_PW="$PW"
OUT=$(cryptocore derive --password-env CC_PW --iterations 600000 --length 16)
KEY=${OUT% *}; SALT=${OUT#* }
echo "Соль (сохраните): $SALT"
cryptocore --algorithm aes --mode gcm --encrypt --key $KEY --input secret.txt --output secret.enc
unset CC_PW PW KEY
```

## Устранение неполадок

| Сообщение | Причина | Что делать |
|---|---|---|
| `Ошибка: Ключ AES-128 должен содержать ровно 32 шестнадцатеричных символа.` | ключ неверной длины или содержит не-hex символы | проверьте длину (32 символа) и алфавит `0-9a-f` |
| `Ошибка: Для расшифрования параметр --key обязателен.` | ключ не указан при расшифровании | укажите `--key` (тот, что использовался при шифровании) |
| `Ошибка: Входной файл не найден: …` | неверный путь | проверьте путь и текущий каталог |
| `Ошибка: Не удалось записать файл '…': … No such file or directory` | нет каталога для `--output` | создайте каталог |
| `Нет доступа к входному файлу` / `Permission denied` | нет прав на чтение/запись | проверьте права (`ls -l`), владельца |
| `Ошибка: Входной файл должен содержать минимум 16 байт для хранения IV.` | файл не является шифртекстом CryptoCore или обрезан | проверьте файл; для чужого формата задайте `--iv` |
| `Ошибка: --iv нельзя указывать при шифровании.` | IV создаётся автоматически | уберите `--iv` |
| `Ошибка: --aad поддерживается только в режимах gcm и etm.` | AAD с режимом без аутентификации | используйте `gcm` или `etm` |
| `Ошибка: AAD должен быть строкой HEX чётной длины` | `--aad` не в HEX | закодируйте текст в HEX (см. раздел про AAD) |
| `[ERROR] Authentication failed: AAD mismatch or ciphertext tampered` | неверный ключ или AAD, файл изменён/повреждён | проверьте ключ и AAD; файл считайте недоверенным |
| Ошибка дополнения PKCS#7 при расшифровании CBC/ECB | неверный ключ или повреждённый файл | проверьте ключ; CBC не обнаруживает подмену, используйте GCM |
| `[ERROR] HMAC verification failed` | изменён файл, не тот ключ или чужой MAC-файл | проверьте ключ, алгоритм (`sha256`/`sha3-256`) и файл |
| `Ошибка: Для AES-CMAC ключ должен содержать ровно 32 шестнадцатеричных символов (16 байт).` | неверная длина ключа CMAC | используйте 16-байтовый ключ |
| `Ошибка: Переменная окружения '…' не задана.` | `--password-env` указывает на пустую переменную | `export VAR=…` перед запуском |
| `Ошибка: Соль не может быть пустой.` | `--salt ""` | не указывайте `--salt` или передайте HEX |
| Предупреждение «малое число итераций» | `--iterations` меньше 10 000 | для реальных паролей — не менее 100 000 (лучше 600 000) |
| Предупреждение «ключ выглядит слабым» | одинаковые или последовательные байты | используйте случайный ключ |
| `cryptocore: command not found` | не выполнен `pip install -e .` или не активировано окружение | активируйте `.venv` или запускайте `python -m cryptocore.cli_parser` |
| `ModuleNotFoundError: Crypto` | не установлен PyCryptodome | `pip install -r requirements.txt` |
| Шифрование очень больших файлов завершается `MemoryError` | при шифровании файл читается в память целиком | делите файл на части; хеширование/HMAC/CMAC потоковые и ограничений по размеру не имеют |

## Рекомендации по безопасности

### Управление ключами

- Генерируйте ключи случайно: `cryptocore … --encrypt` без `--key`, либо
  `python -c "import os; print(os.urandom(16).hex())"`. Не придумывайте ключи вручную.
- **Не передавайте ключ в командной строке на общих машинах**: он виден другим
  пользователям (`ps`) и сохраняется в истории оболочки. Утилита предупреждает
  об этом. Лучше вынести ключ в защищённый файл и подставлять его командой
  (`KEY=$(cat key.hex)`), очищая переменную после использования.
- Не храните ключ рядом с шифртекстом и не отправляйте их одним каналом.
- Один ключ — одна цель: не используйте ключ шифрования как ключ HMAC.
  Получайте независимые ключи из мастер-ключа функцией `kdf.derive_key`.
- Делайте резервную копию ключа: потерянный ключ означает потерянные данные.
- Менять ключи нужно регулярно и после любого подозрения на компрометацию.

### Выбор режима

1. **По умолчанию — `gcm`** (подмена обнаруживается, быстро для учебной реализации).
   Никогда не шифруйте два файла одним ключом с одинаковым nonce: утилита
   генерирует nonce автоматически, поэтому не задавайте его вручную.
2. `etm` — если нужна простая и проверяемая схема «шифрование + HMAC».
3. `ctr`, `cfb`, `ofb`, `cbc` — только когда целостность обеспечена другим
   способом (например, отдельным HMAC) или нужна совместимость с чужим форматом.
   Эти режимы **не обнаружат подмену**.
4. **`ecb` не используйте для реальных данных**: одинаковые блоки открытого
   текста дают одинаковые блоки шифртекста, структура данных видна.

### Пароли

- Длинная фраза из 4–6 случайных слов лучше «сложного» короткого пароля.
- Не передавайте пароль через `--password` на общих машинах: используйте
  `--password-file` (права `600`) или `--password-env`.
- Используйте не менее 100 000 итераций PBKDF2 (рекомендация OWASP — 600 000) и
  случайную соль (по умолчанию создаётся автоматически; её нужно **сохранить**,
  соль не секретна).
- Не используйте один пароль для разных целей.
- PBKDF2 не защищает от перебора на GPU так же хорошо, как Argon2/scrypt.

### Прочее

- Проверяйте результат: после шифрования расшифруйте файл и сравните с оригиналом.
- Не доверяйте выходному файлу при коде возврата, отличном от 0.
- Удаляйте открытые копии, когда они больше не нужны (учтите журналы и резервные копии).
- Сообщения об уязвимостях — по правилам из [SECURITY.md](../SECURITY.md).

## Краткая шпаргалка

```bash
# --- Шифрование (AES-128) ---
cryptocore --algorithm aes --mode MODE --encrypt --key KEY32 --input IN --output OUT
cryptocore --algorithm aes --mode MODE --decrypt --key KEY32 --input IN --output OUT
#   MODE: ecb | cbc | cfb | ofb | ctr | gcm | etm      KEY32: 32 hex-символа
#   --aad HEX        (только gcm/etm)       --iv HEX   (только расшифрование)
#   без --key при шифровании → случайный ключ выводится на экран

# --- Хеши ---
cryptocore dgst --algorithm sha256   --input FILE [--output OUT]      # '-' = stdin
cryptocore dgst --algorithm sha3-256 --input FILE

# --- HMAC / CMAC ---
cryptocore dgst --algorithm sha256 --hmac --key HEX --input FILE [--output MAC]
cryptocore dgst --algorithm sha256 --hmac --key HEX --input FILE --verify MAC
cryptocore dgst --cmac --key KEY32 --input FILE [--output MAC | --verify MAC]

# --- Ключ из пароля ---
cryptocore derive (--password P | --password-file F | --password-env VAR)
                  [--salt HEX] [--iterations N=100000] [--length N=32] [--output FILE]

# Код возврата: 0 — успех, 1 — ошибка или провал проверки подлинности.
```

| Нужно | Режим |
|---|---|
| защитить файл и обнаружить подмену | `gcm` |
| то же, но «шифрование + HMAC» | `etm` |
| совместимость с `openssl enc -aes-128-cbc` | `cbc` (с `--iv` при расшифровании чужих файлов) |
| тесты, сравнение с эталоном | `ecb` |

## Сравнение с OpenSSL и GPG

| Задача | CryptoCore | OpenSSL | GPG |
|---|---|---|---|
| Шифрование AES-128-CBC | `cryptocore --algorithm aes --mode cbc --encrypt --key K --input f --output f.enc` | `openssl enc -aes-128-cbc -K K -iv IV -in f -out f.enc` | `gpg --symmetric --cipher-algo AES128 f` |
| Формат IV | автоматически, первые 16 байт файла | задаётся вручную (`-iv`) | внутри контейнера OpenPGP |
| Аутентифицированное шифрование | `--mode gcm` / `etm` | `openssl enc` не поддерживает GCM; используйте `openssl cms`/API | по умолчанию (MDC) |
| SHA-256 файла | `cryptocore dgst --algorithm sha256 --input f` | `openssl dgst -sha256 f` | `gpg --print-md SHA256 f` |
| HMAC | `dgst --hmac --key HEX` | `openssl dgst -sha256 -mac HMAC -macopt hexkey:HEX f` | — |
| CMAC | `dgst --cmac --key HEX` | `openssl mac -cipher AES-128-CBC -macopt hexkey:HEX CMAC` | — |
| PBKDF2 | `cryptocore derive --password P --salt S --iterations N` | `openssl kdf -keylen 32 -kdfopt digest:SHA256 -kdfopt pass:P -kdfopt hexsalt:S -kdfopt iter:N PBKDF2` | внутренний S2K |
| Ключи | вы управляете ключом и IV сами | то же | связка ключей, парольные фразы, открытые ключи |
| Асимметричное шифрование, подписи | нет | да | да |

Практические замечания:

- Файл, зашифрованный CryptoCore в режимах `cbc/cfb/ofb/ctr` без указанного IV,
  содержит IV в первых 16 байтах. Для расшифрования `openssl` отделите IV:
  `head -c 16 f.enc | xxd -p` (IV) и `tail -c +17 f.enc > body.bin`
  (шифртекст), затем `openssl enc -d -aes-128-cbc -K … -iv … -in body.bin`.
- Результаты `dgst`/HMAC/CMAC/PBKDF2 совпадают с OpenSSL побайтно (проверено
  автоматическими тестами `tests/integration/test_interop_system_tools.py`).
- GPG выбирайте, когда нужны открытые ключи, подписи и управление доверием;
  CryptoCore — для обучения и работы с симметричными примитивами.
