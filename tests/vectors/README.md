# tests/vectors/ — известные ответы (KAT)

`kat_vectors.json` — сводный файл официальных тестовых векторов по всем
алгоритмам проекта; `test_known_answer_vectors.py` прогоняет каждый вектор
через «сырые» функции библиотеки (без CLI).

Источники значений — в поле `_provenance` JSON:

| Раздел | Источник |
|---|---|
| `aes_sp800_38a` | NIST SP 800-38A (F.1.1–F.5.1, AES-128); эталон вычислен PyCryptodome 3.23.0 на стандартных входах и перекрёстно сверен с OpenSSL; первый блок ECB сверен с опубликованным вектором NIST |
| `gcm_sp800_38d` | NIST SP 800-38D / McGrew-Viega, Test Cases 1–4 |
| `sha256_fips180_4` | FIPS 180-4 (пустая, `abc`, 448 бит, 896 бит, миллион `a`) |
| `sha3_256_fips202` | FIPS 202 (те же пять случаев) |
| `hmac_rfc4231_sha256` | RFC 4231, Test Cases 1–4, 6, 7 |
| `cmac_sp800_38b` | NIST SP 800-38B, пример 1 (включая подключи K1/K2) |
| `pbkdf2_hmac_sha256` | входы RFC 6070 с эталонами для HMAC-SHA256 + вектор RFC 7914 (разд. 11) |

Запуск: `pytest -q tests/vectors/` или целиком через `python tests/run_tests.py`.
