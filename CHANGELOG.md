# Журнал изменений

Формат — [Keep a Changelog](https://keepachangelog.com/ru/1.1.0/), версионирование —
[SemVer](https://semver.org/lang/ru/). Версии `1.1.0`–`1.6.0` присвоены спринтам
ретроспективно по их номерам (файл `pyproject.toml` до спринта 7 версию не менял);
состав спринтов 1–4 восстановлен по описанию проекта в `README.md` и `TESTING.md`.

## [1.8.0] — (Sprint 8: полировка, тесты, документация)

### Добавлено
- Модуль `cryptocore.aes` (`encrypt_block`, `decrypt_block`, `new_cipher`): единая
  точка доступа к блочному шифру; режимы и CMAC используют его вместо прямых
  вызовов PyCryptodome.
- Документация: `docs/API.md` (все модули, сигнатуры, исключения, примеры,
  безопасность, диаграмма зависимостей, версии), `docs/USERGUIDE.md`
  (установка, сценарии, troubleshooting, безопасность, шпаргалка, сравнение с
  OpenSSL/GPG), `docs/DEVELOPMENT.md`, примеры в `docs/examples/`.
- Docstring (русский, Google-style) у всех модулей, публичных функций, классов и методов.
- Тестовый набор в каталогах `tests/unit`, `tests/integration`, `tests/vectors`,
  `tests/performance`; единый запуск `python tests/run_tests.py`.
- Известные ответы (KAT) в `tests/vectors/`: NIST SP 800-38A (ECB, CBC, CFB, OFB,
  CTR), SP 800-38D (GCM), SP 800-38B (CMAC), FIPS 180-4, FIPS 202, RFC 4231,
  RFC 6070/7914.
- Новые тесты: сквозные сценарии CLI для всех режимов, негативные тесты
  (неверные входные данные, провал аутентификации, ошибки файловой системы),
  совместимость с OpenSSL / `sha256sum` / `openssl mac` / `openssl kdf`, память
  (затирание пароля, потоковая обработка, файл > 1 ГБ по запросу), модульные тесты
  для `aes`, Encrypt-then-MAC, `file_io`, API хешей и вспомогательных функций CLI,
  проверка документации и метаданных проекта.
- `scripts/benchmark_aes.py`; `requirements-lock.txt` (точные версии);
  `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, `Makefile` (`make test`).

### Изменено
- Тесты перенесены из плоского `tests/` в `tests/unit` и `tests/integration`;
  общая настройка путей — `tests/conftest.py`.
- Версия пакета: `cryptocore.__version__` приведена в соответствие с
  `pyproject.toml` (`1.8.0`; раньше в `__init__.py` значилось `1.0.0`).
- `README.md` и `TESTING.md`: актуальные пути тестов и структура проекта.

### Безопасность
- Проведён обзор кода по чек-листу (см. `SECURITY.md`): жёстко заданных ключей нет,
  случайные значения берутся из `os.urandom`, теги сравниваются за постоянное
  время, при провале аутентификации выходной файл не создаётся.

## [1.7.0] — Sprint 7: вывод ключей
- `cryptocore derive`: PBKDF2-HMAC-SHA256 (RFC 8018) с нуля, ускоренный цикл, эталонная реализация.
- Пароль из аргумента, файла, stdin или переменной окружения; затирание буфера пароля.
- Иерархия ключей `derive_key(master_key, context, length)`.
- Тесты RFC 6070/7914, сверка с `hashlib` и `openssl kdf`; `scripts/benchmark_pbkdf2.py`.

## [1.6.0] — Sprint 6: аутентифицированное шифрование
- AES-GCM (NIST SP 800-38D): GHASH и GF(2^128) с нуля; режим `--mode gcm`.
- Encrypt-then-MAC (AES-CTR + HMAC-SHA256): режим `--mode etm`.
- Параметр `--aad`; проверка тега до расшифрования; атомарная запись результата;
  `AuthenticationError`, `NonceReuseError`.

## [1.5.0] — Sprint 5: коды аутентификации сообщений
- HMAC (RFC 2104) поверх собственных SHA-256 и SHA3-256: `dgst --hmac --key`.
- AES-CMAC (NIST SP 800-38B): `dgst --cmac --key`.
- Проверка `--verify` с кодом возврата 0/1, сравнение за постоянное время.
- Тесты RFC 4231, NIST SP 800-38B.

## [1.3.0]–[1.4.0] — Sprints 3–4: хеширование
- SHA-256 (FIPS 180-4) и SHA3-256 (FIPS 202) с нуля; команда `dgst`.
- Потоковая обработка файлов и stdin; формат вывода, совместимый с `sha256sum`.
- Тесты векторов NIST, границ дополнения, лавинного эффекта; сверка с системными утилитами;
  `scripts/benchmark_hash.py`, `scripts/large_file_test.py`.

## [1.1.0]–[1.2.0] — Sprints 1–2: шифрование и случайность
- CLI шифрования файлов AES-128: ECB, CBC, CFB, OFB, CTR; дополнение PKCS#7.
- Автоматический IV, автоматическая генерация ключа, предупреждение о слабых ключах.
- CSPRNG на основе `os.urandom`; статистическое тестирование NIST STS.
- Тесты совместимости с OpenSSL.
