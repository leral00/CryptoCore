# CryptoCore: руководство разработчика

Версия документа: **1.8.0**. Для пользователей CLI см. [USERGUIDE.md](USERGUIDE.md),
для описания интерфейса библиотеки — [API.md](API.md).

## Содержание

1. [Окружение](#окружение)
2. [Структура репозитория](#структура-репозитория)
3. [Архитектура](#архитектура)
4. [Тестирование](#тестирование)
5. [Стиль кода и документация](#стиль-кода-и-документация)
6. [Как добавить режим или алгоритм](#как-добавить-режим-или-алгоритм)
7. [Проверки безопасности и качества](#проверки-безопасности-и-качества)
8. [Зависимости и версии](#зависимости-и-версии)
9. [Выпуск версии](#выпуск-версии)
10. [Известные ограничения](#известные-ограничения)

## Окружение

```bash
git clone <адрес-репозитория> CryptoCore && cd CryptoCore
python3 -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt                    # PyCryptodome, pytest, cryptography
pip install -e .                                       # команда `cryptocore` (необязательно для тестов)
python tests/run_tests.py                              # весь набор тестов одной командой
```

Тесты добавляют `src` в `sys.path` сами (`tests/conftest.py`), поэтому
`pip install -e .` для их запуска не обязателен. Минимальная версия Python — 3.9:
не используйте синтаксис новее (`match`, `X | Y` в runtime-выражениях и т. п.;
аннотации безопасны благодаря `from __future__ import annotations`).

## Структура репозитория

```text
CryptoCore/
├── src/cryptocore/            # библиотека и CLI
│   ├── aes.py                 # блок AES (единственный вход к PyCryptodome)
│   ├── modes/                 # ecb, cbc, cfb, ofb, ctr, gcm
│   ├── hash/                  # SHA-256, SHA3-256
│   ├── mac/                   # HMAC, CMAC
│   ├── kdf/                   # PBKDF2, иерархия ключей
│   ├── aead/                  # Encrypt-then-MAC, исключения
│   ├── csprng.py, file_io.py
│   └── cli_parser.py, dgst_cli.py, derive_cli.py
├── tests/
│   ├── unit/                  # модульные тесты (по модулям: test_aes.py, test_hmac_vectors.py, …)
│   ├── integration/           # сквозные тесты CLI и совместимость с внешними инструментами
│   ├── vectors/               # известные ответы (KAT): kat_vectors.json + тест
│   ├── performance/           # лёгкие бенчмарки
│   ├── conftest.py, cli_helpers.py
│   └── run_tests.py           # единая точка запуска
├── scripts/                   # бенчмарки, проверка файла > 1 ГБ, данные для NIST STS
├── docs/                      # API.md, USERGUIDE.md, DEVELOPMENT.md, examples/
├── CHANGELOG.md, CONTRIBUTING.md, SECURITY.md
├── requirements.txt, requirements-dev.txt, requirements-lock.txt, pyproject.toml
└── README.md, TESTING.md
```

## Архитектура

Слои (зависимости направлены вниз, циклов нет):

```text
CLI (cli_parser, dgst_cli, derive_cli)
   ↓
aead (EtM)    kdf (PBKDF2, derive_key)
   ↓               ↓
modes (ECB…GCM)   mac (HMAC, CMAC)
   ↓               ↓
aes ───────────  hash (SHA-256, SHA3-256)
   ↓
PyCryptodome (AES-ECB, одна блочная операция)
```

Принципы:

- **Одна внешняя зависимость.** Блок AES берётся из PyCryptodome только в
  `aes.py`. Режимы, GHASH, CMAC, HMAC, SHA-2/3, PBKDF2 написаны в проекте.
- **Ошибки — исключениями, CLI превращает их в код 1.** Библиотека бросает
  `ValueError`/`TypeError`/`AuthenticationError`/`OSError`; только модули CLI
  печатают сообщения и возвращают коды.
- **Проверка до расшифрования.** AEAD сначала проверяет тег, потом
  расшифровывает; результат записывается атомарно (`write_binary_file_atomic`).
- **Потоковость там, где это возможно.** Хеши, HMAC и CMAC читают файл блоками;
  шифрование читает файл целиком (ограничение, см. ниже).
- **Секретные сравнения** — только через `constant_time_equal`.
- Подробная диаграмма модулей — в [API.md](API.md#карта-модулей-и-зависимости).

## Тестирование

### Запуск

| Задача | Команда |
|---|---|
| весь набор | `python tests/run_tests.py` (или `pytest`) |
| только модульные | `python tests/run_tests.py unit` |
| только интеграционные | `python tests/run_tests.py integration` |
| известные ответы (NIST/RFC) | `python tests/run_tests.py vectors` |
| бенчмарки | `python tests/run_tests.py performance -s` |
| один файл | `pytest tests/unit/test_gcm.py -q` |
| с покрытием | `pytest --cov=cryptocore --cov-report=term-missing` (нужен `pytest-cov`) |
| файл > 1 ГБ | `CRYPTOCORE_LARGE_TESTS=1 pytest tests/integration/test_large_files.py` (десятки минут) |

`run_tests.py` завершается кодом 0 при успехе и 1 при любых падениях. Дополнительные
аргументы передаются в pytest.

### Что покрывает набор (TEST-1 … TEST-8 спринта 8)

| Требование | Где |
|---|---|
| TEST-1 модульные тесты по модулям | `tests/unit/test_aes.py`, `test_ecb.py`, `test_modes.py` (CBC/CFB/OFB/CTR), `test_gcm.py`, `test_etm.py`, `test_hmac_vectors.py`, `test_cmac.py`, `test_sha256.py`, `test_sha3_256.py`, `test_pbkdf2.py`, `test_hkdf.py`, `test_csprng.py`, `test_file_io.py`, `test_hash_api.py`, `test_cli_helpers.py` |
| TEST-2 известные ответы | `tests/vectors/` (SP 800-38A, SP 800-38D, FIPS 180-4, FIPS 202, RFC 4231, RFC 6070, SP 800-38B) + векторы в unit-тестах |
| TEST-3 сквозные тесты CLI | `tests/integration/test_cli_roundtrip_modes.py` и тесты по командам |
| TEST-4 негативные тесты | `tests/unit/test_negative_inputs.py`, `tests/integration/test_cli_negative.py`, `test_gcm_security.py` |
| TEST-5 производительность | `tests/performance/`, `scripts/benchmark_*.py` |
| TEST-6 совместимость | `tests/integration/test_openssl*.py`, `test_interop_system_tools.py` |
| TEST-7 память | `tests/unit/test_memory_safety.py`, `tests/integration/test_large_files.py`, `scripts/large_file_*.py` |
| TEST-8 один запуск | `tests/run_tests.py` |

Тесты внешних инструментов (OpenSSL, `sha256sum`, `cryptography`) автоматически
пропускаются, если инструмента нет. Тесты прав доступа пропускаются под
пользователем root и в Windows.

### Правила написания тестов

- Имена файлов в каталогах `unit/`, `integration/`, `vectors/`, `performance/`
  **уникальны** (в каталогах нет `__init__.py`).
- Тесты не пишут за пределы `tmp_path` и не зависят от текущего каталога.
- Новый алгоритм обязан иметь известные ответы из первоисточника (NIST/RFC) и
  сверку с независимой реализацией (`hashlib`, `hmac`, OpenSSL, `cryptography`).
- Каждый публичный интерфейс — минимум один успешный тест и тесты на ошибки.
- Не используйте реальные ключи и пароли; тестовые ключи — очевидно тестовые.

### Известные ответы (KAT)

Источники: NIST SP 800-38A (приложение F), SP 800-38D (тест-кейсы 1–4), SP 800-38B
(приложение D), FIPS 180-4, FIPS 202 (примеры NIST), RFC 4231, RFC 6070 и RFC 7914
(PBKDF2-HMAC-SHA256). Значения хранятся в `tests/vectors/kat_vectors.json`,
источники указаны в поле `_provenance`.

## Стиль кода и документация

- PEP 8, строки до ~100 символов, имена в `snake_case`, классы в `CamelCase`.
- **Каждый модуль, публичная функция, класс и метод имеют docstring**
  (проверяется тестом `tests/unit/test_docs_and_metadata.py`). Формат — Google-style
  на русском языке:

  ```python
  def encrypt_cbc(data: bytes, key: bytes, iv: bytes) -> bytes:
      """Краткое описание в одну строку.

      Args:
          data: пояснение, ограничения.
          ...

      Returns:
          bytes: что возвращается.

      Raises:
          ValueError: когда именно.

      Security:
          Предупреждения, если применимо.
      """
  ```

- Комментарии объясняют «почему», а не «что».
- Публичный интерфейс описывается в `docs/API.md`; тест проверяет, что каждое
  публичное имя там упомянуто. Изменили сигнатуру — обновите документ.
- Сообщения об ошибках — по-русски, без секретов (ключей, паролей, открытого текста).
- Не добавляйте `print` в библиотечный код (только в модули CLI).

## Как добавить режим или алгоритм

Пример: новый режим работы AES.

1. Создайте `src/cryptocore/modes/<name>.py`; блок AES берите через
   `from ..aes import new_cipher`. Добавьте docstring модуля и функций.
2. Подключите режим в `cli_parser.py` (список `--mode`, `encrypt_data`,
   `decrypt_data`; для AEAD — `run_aead`).
3. Тесты: известные ответы в `tests/vectors/kat_vectors.json` и
   `test_known_answer_vectors.py`; модульные — в `tests/unit/test_<name>.py`;
   сквозной — добавьте режим в `ALL_MODES` в `tests/cli_helpers.py`;
   совместимость — `tests/integration/test_openssl_modes.py`; ошибки — в
   `test_negative_inputs.py`.
4. Документация: раздел в `docs/API.md`, пример и строка в `docs/USERGUIDE.md`,
   запись в `CHANGELOG.md`.
5. Выполните чек-лист безопасности ([SECURITY.md](../SECURITY.md)) и
   `python tests/run_tests.py`.

## Проверки безопасности и качества

Чек-лист (QA-1, QA-2). Отметьте пункты перед каждым релизом:

- [ ] Нет жёстко заданных ключей и паролей в `src/` (проверяется тестом).
- [ ] Случайные значения — только `os.urandom` / `csprng` (нет модуля `random`).
- [ ] Сравнение тегов и MAC — `constant_time_equal`.
- [ ] Проверка тега выполняется до расшифрования; при ошибке вывод не создаётся.
- [ ] Секреты не попадают в `stdout`/`stderr`/логи (исключение: ключ, который
      утилита сама сгенерировала по просьбе пользователя; `derive` выводит ключ по определению).
- [ ] Буферы паролей затираются (best effort).
- [ ] Входные данные проверяются (длины, типы, HEX); ошибки не раскрывают секреты.
- [ ] ECB используется только в тестах и демонстрациях.
- [ ] Целые числа ограничены масками/длинами (счётчики CTR/GCM, длины AAD и данных).
- [ ] Зависимости зафиксированы в `requirements-lock.txt`.

Итоги проверки версии 1.8.0 приведены в [SECURITY.md](../SECURITY.md#результаты-проверки-версии-180).

## Зависимости и версии

| Пакет | Назначение | Файл |
|---|---|---|
| `pycryptodome` | блок AES (рантайм) | `requirements.txt` (`>=3.20`) |
| `pytest`, `cryptography`, `pytest-cov` | тесты, эталон GCM, покрытие | `requirements-dev.txt` |

`requirements.txt` и `requirements-dev.txt` задают допустимые диапазоны,
`requirements-lock.txt` — **точные версии**, с которыми проект проверен. При
обновлении зависимости: обновите lock-файл, прогоните весь набор тестов, внесите
запись в `CHANGELOG.md`.

Версионирование — SemVer: `MAJOR.MINOR.PATCH`. Номер версии хранится в трёх
местах, которые обязаны совпадать (проверяется тестом): `pyproject.toml`,
`src/cryptocore/__init__.py`, заголовок последнего релиза в `CHANGELOG.md`.

## Выпуск версии

1. Обновите версию в `pyproject.toml` и `src/cryptocore/__init__.py`.
2. Допишите `CHANGELOG.md` (раздел `[X.Y.Z] — дата`).
3. Обновите даты/версии в документах `docs/*.md`.
4. `python tests/run_tests.py` — всё зелёное; при необходимости файл > 1 ГБ.
5. Пройдите чек-лист безопасности.
6. Поставьте git-тег `vX.Y.Z`.

## Известные ограничения

- Проект учебный: нет независимого аудита, реализации SHA-2/SHA-3/GHASH/HMAC на
  чистом Python **не защищены от атак по сторонним каналам** (время, кэш) и
  заметно медленнее `hashlib` и OpenSSL.
- `cryptocore.aes` и режимы используют блок AES из PyCryptodome.
- Шифрование читает файл целиком в память (размер ограничен ОЗУ); хеширование,
  HMAC и CMAC потоковые.
- CLI поддерживает только AES-128 (ключ 32 hex-символа); библиотечный GCM
  поддерживает ключи 128/192/256 бит.
- Очистка памяти (`bytearray`) — best effort: интерпретатор Python может
  оставлять копии строк.
- PBKDF2 в чистом Python значительно медленнее `hashlib.pbkdf2_hmac`.
