# Тестирование CryptoCore

> Тесты перенесены в `tests/unit`, `tests/integration`, `tests/vectors`, `tests/performance`.
> Весь набор запускается одной командой `python tests/run_tests.py`; структура и правила — в
> [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md). Пути в командах ниже уже
> обновлены под новую раскладку (`tests/unit/…`, `tests/integration/…`).

## 1. Автоматические тесты

```bash
pytest -q tests/unit/test_csprng.py   # уникальность 1000 ключей, доля единичных битов, ошибки
pytest -q tests/integration/test_cli.py      # генерация ключа, шифрование -> расшифрование
pytest -q                        # все тесты, включая совместимость с OpenSSL (Sprint 2)
```

## 2. NIST Statistical Test Suite (STS)

### 2.1. Генерация тестовых данных

```bash
python scripts/generate_nist_data.py 10 nist_test_data.bin
```

Создаётся файл 10 МБ (80 000 000 бит) с выходом `generate_random_bytes`.
Допустимо 1–100 МБ.

### 2.2. Установка NIST STS

Скачайте STS с сайта NIST (https://csrc.nist.gov/projects/random-bit-generation/documentation-and-software),
распакуйте и соберите (Linux / WSL / MSYS2):

```bash
cd sts-2.1.2
make
```

### 2.3. Запуск

```bash
./assess 1000000
```

Ответы на интерактивные запросы:

1. `0` — Input File;
2. путь к `nist_test_data.bin`;
3. `1` — применить все 15 тестов;
4. параметры по умолчанию (`0`);
5. количество потоков (bitstreams): `80`;
6. `1` — двоичный формат файла.

10 МБ = 80 000 000 бит = 80 потоков по 1 000 000 бит.
Для другого размера файла число потоков = размер_в_битах / 1 000 000.

### 2.4. Результаты

Отчёт: `experiments/AlgorithmTesting/finalAnalysisReport.txt`.

Критерий успеха: p-value >= 0.01 для большинства тестов (доля прошедших потоков
должна быть в допустимом интервале, указанном в отчёте). Единичные провалы
статистически ожидаемы (при уровне значимости 0.01 примерно 1% потоков), массовые — нет.

### 2.5. Результаты запуска

**Условия запуска**

| Параметр | Значение |
|---|---|
| Дата запуска | 12.10.2026 |
| Тестируемый генератор | `cryptocore.csprng.generate_random_bytes` (`os.urandom`) |
| Файл данных | `nist_test_data.bin`, 10 000 000 байт (80 000 000 бит), создан `scripts/generate_nist_data.py` |
| Инструмент | NIST Statistical Test Suite 2.1.2 |
| Окружение | Ubuntu (WSL) на Windows, gcc 15.2.0 |
| Команда | `./assess 1000000` |
| Режим | Input File, формат Binary, применены все 15 тестов |
| Число потоков / длина потока | 80 / 1 000 000 бит |

**Итог**

| Показатель | Результат |
|---|---|
| Тестов, помеченных `*` (провал) в `finalAnalysisReport.txt` | 0 (`grep -c "\*" finalAnalysisReport.txt` вернул `0`) |
| Минимальный P-VALUE среди строк, приведённых ниже | 0.016431 (NonOverlappingTemplate), что не меньше порога 0.01 |
| Минимальная доля прошедших потоков среди строк, приведённых ниже | 78/80 |
| Допустимая доля прошедших потоков для 80 потоков | около 0.957, то есть не менее 77 из 80 (формула STS: p ± 3·sqrt(p(1−p)/m), p = 0.99) |

**Вывод.** Ни один из применённых тестов не выявил отклонений от случайности: P-value
равномерно распределены (значения выше 0.01), доля прошедших потоков во всех приведённых строках (78–80 из 80)
выше допустимого порога. Значения 78/80 и 79/80 статистически ожидаемы при уровне
значимости 0.01. Критерий успеха (p-value ≥ 0.01 для большинства тестов) выполнен.

**Выдержка из `experiments/AlgorithmTesting/finalAnalysisReport.txt`**:

```text
------------------------------------------------------------------------------
RESULTS FOR THE UNIFORMITY OF P-VALUES AND THE PROPORTION OF PASSING SEQUENCES
------------------------------------------------------------------------------
   generator is <nist_test_data.bin>
------------------------------------------------------------------------------
 C1  C2  C3  C4  C5  C6  C7  C8  C9 C10  P-VALUE  PROPORTION  STATISTICAL TEST
------------------------------------------------------------------------------
  9   5   7   7  16   5   9   7   9   6  0.242986     80/80      Frequency
  7  15   4   2   5   8  10  13  10   6  0.029796     79/80      BlockFrequency
  9  10   4   6   6   5  10  10  10  10  0.663130     80/80      CumulativeSums
  6  10   9   8   5  12   3   6  11  10  0.392456     80/80      CumulativeSums
  6   7  11   9   3   8   7   7  12  10  0.559523     80/80      Runs
 11   6   7   7   5  10  10   7   8   9  0.894201     79/80      LongestRun
  5   7  11  12   9   3  12   6   7   8  0.330628     80/80      Rank
  4   6  10  11   7   7   6  10   7  12  0.585209     80/80      FFT
  8   6  10   9   8  12   5  11   5   6  0.637119     80/80      NonOverlappingTemplate
  9   6   8  12   8   9   9   7   7   5  0.894201     80/80      NonOverlappingTemplate
  8  10   8  10   8  12   7   6   9   2  0.509162     79/80      NonOverlappingTemplate
  5  12   6  10   9   5   4  14  12   3  0.048716     80/80      NonOverlappingTemplate
 10   8   8   7   6   8   8   6  11   8  0.973388     79/80      NonOverlappingTemplate
 10   8   8   7   6   9  11   6   5  10  0.875539     80/80      NonOverlappingTemplate
  6   9   8   6   6   9  10   7  13   6  0.739918     80/80      NonOverlappingTemplate
  6   3   8   9  10   9   9  11   9   6  0.714660     79/80      NonOverlappingTemplate
  7  13  12   8   6   2  10   8   8   6  0.258961     79/80      NonOverlappingTemplate
  6   7   8   4   8  10   9  14   9   5  0.437274     79/80      NonOverlappingTemplate
 10   6   6   8   8   4   6  11  11  10  0.663130     79/80      NonOverlappingTemplate
  7   5  10   7  13   7   8   5  13   5  0.311542     80/80      NonOverlappingTemplate
 11   9   3   6   8  12   6   7   9   9  0.559523     79/80      NonOverlappingTemplate
 11   4  14   7   8   7   5   6  12   6  0.213309     79/80      NonOverlappingTemplate
 12   6  11   8   6   6   8   7   7   9  0.834308     79/80      NonOverlappingTemplate
  6  11  10   6   6   4  16   8   8   5  0.113706     80/80      NonOverlappingTemplate
 13   8   7   5   9   8   5   9  10   6  0.663130     79/80      NonOverlappingTemplate
  4  11   7   3   7   9  14  13   8   4  0.061841     80/80      NonOverlappingTemplate
  7   6   8   4   6  10   8   9  13   9  0.637119     79/80      NonOverlappingTemplate
  4   5  10  10   3   7  12   7  15   7  0.072289     79/80      NonOverlappingTemplate
 10  12  12   7   6   8   5   8   7   5  0.585209     79/80      NonOverlappingTemplate
 12   5   6   6   7   6  15  10   7   6  0.213309     78/80      NonOverlappingTemplate
 10  11  11   4   9   5  11   6   3  10  0.258961     80/80      NonOverlappingTemplate
 11   8  15   7   3   2  13  10   5   6  0.016431     78/80      NonOverlappingTemplate
 10  11   4  11   8  11   5   4  10   6  0.350485     80/80      NonOverlappingTemplate
```

Полный отчёт содержит результаты всех 15 тестов (188 строк); при проверке
`grep -c "\*" finalAnalysisReport.txt` не нашёл ни одной строки с пометкой `*`.

## 3. Ручная проверка CLI

Команды для PowerShell, запускаются в корне проекта с активированным `.venv`.

### 3.1. Подготовка

```powershell
echo "hello" > plaintext.txt
```

### 3.2. Шифрование без `--key` (CLI-3, KEY-1, KEY-2)

```powershell
cryptocore --algorithm aes --mode ctr --encrypt --input plaintext.txt --output ciphertext.bin
```

Результат запуска:

```text
[INFO] Generated random key: 282cc504d55e6320e392b5bc1d51ca77
Готово: ciphertext.bin
```

Ключ выведен ровно один раз, его длина 32 hex-символа (16 байт), предупреждение про
передачу ключа через командную строку не выводится, так как `--key` не указывался.

### 3.3. Расшифрование сгенерированным ключом (TEST-1)

```powershell
cryptocore --algorithm aes --mode ctr --decrypt --key 282cc504d55e6320e392b5bc1d51ca77 --input ciphertext.bin --output decrypted.txt
fc.exe /b plaintext.txt decrypted.txt
(Get-FileHash plaintext.txt).Hash -eq (Get-FileHash decrypted.txt).Hash
```

Результат запуска:

```text
Предупреждение: передача ключа через командную строку может быть небезопасной.
Готово: decrypted.txt
Сравнение файлов plaintext.txt и DECRYPTED.TXT
FC: различия не найдены
True
```

Расшифрованный файл побайтно совпадает с исходным.

### 3.4. Расшифрование без `--key` (CLI-4)

```powershell
cryptocore --algorithm aes --mode ctr --decrypt --input ciphertext.bin --output x.txt
```

Результат запуска:

```text
Ошибка: Для расшифрования параметр --key обязателен.
```

Программа сообщает об ошибке и не выполняет расшифрование.

### 3.5. Предупреждение о слабом ключе (CLI-5)

```powershell
cryptocore --algorithm aes --mode ecb --encrypt --key 00000000000000000000000000000000 --input plaintext.txt --output w.bin
```

Результат запуска:

```text
Предупреждение: передача ключа через командную строку может быть небезопасной.
Предупреждение: указанный ключ выглядит слабым (одинаковые или последовательные байты). Используйте случайный ключ.
Готово: w.bin
```

Слабый ключ принимается, в stderr выводится предупреждение, шифрование выполняется.

Дополнительно (последовательные байты):

```powershell
cryptocore --algorithm aes --mode ecb --encrypt --key 000102030405060708090a0b0c0d0e0f --input plaintext.txt --output w2.bin
```

Результат запуска:
```text
Предупреждение: передача ключа через командную строку может быть небезопасной.
Предупреждение: указанный ключ выглядит слабым (одинаковые или последовательные байты). Используйте случайный ключ.
Готово: w2.bin
```

### 3.6. Ключи и IV различаются между запусками (RNG-5, IV-1)

```powershell
cryptocore --algorithm aes --mode cbc --encrypt --input plaintext.txt --output a.bin
cryptocore --algorithm aes --mode cbc --encrypt --input plaintext.txt --output b.bin
```

Ожидается: два разных сгенерированных ключа.

```text
[INFO] Generated random key: 44d652e5eff1f185d8534b1a9867c8b9
Готово: a.bin

[INFO] Generated random key: 6f0f2e46b5cc49bccf608ad371cd7966
Готово: b.bin
```

IV (первые 16 байт файла) при одном и том же ключе:

```powershell
$k = "3a1f5c7e9b2d4f6081a3c5e7092b4d6f"
cryptocore --algorithm aes --mode cbc --encrypt --key $k --input plaintext.txt --output i1.bin
cryptocore --algorithm aes --mode cbc --encrypt --key $k --input plaintext.txt --output i2.bin
(Get-Content i1.bin -Encoding Byte -TotalCount 16) -join " "
(Get-Content i2.bin -Encoding Byte -TotalCount 16) -join " "
```

Ожидается: две разные строки из 16 чисел. В PowerShell 7 вместо `-Encoding Byte` используйте `-AsByteStream`.

```text
Предупреждение: передача ключа через командную строку может быть небезопасной.
Готово: i1.bin

Предупреждение: передача ключа через командную строку может быть небезопасной.
Готово: i2.bin

144 254 87 97 229 228 76 217 180 225 8 90 22 81 38 93

202 15 95 48 145 14 102 20 117 249 220 87 88 154 60 79
```

### 3.7. Сводка

| Требование | Проверка | Результат |
|---|---|---|
| CLI-3, KEY-1, KEY-2 | 3.2: ключ сгенерирован и выведен один раз | пройдено |
| TEST-1 | 3.3: расшифрование возвращает исходный файл | пройдено |
| CLI-4 | 3.4: ошибка без `--key` при расшифровании | пройдено |
| CLI-5 | 3.5: предупреждение о слабом ключе | пройдено (ключ из нулей) |
| IV-1, RNG-5 | 3.6: ключи и IV различаются | пройдено (разные ключи, разные IV) |


## 4. Хеш-функции 

### 4.1. Автоматические тесты

Перейдите в корневую папку проекта и активируйте виртуальное окружение (пакет должен быть установлен: `pip install -e .`).

Тесты хеш-функций:

```powershell
pytest -q tests/unit/test_sha256.py tests/unit/test_sha3_256.py tests/unit/test_hash_avalanche.py tests/integration/test_dgst_cli.py
```

Все тесты проекта:

```powershell
pytest -q
```

Соответствие тестов требованиям ТЗ:

| Требование | Что проверяется | Где |
|---|---|---|
| TEST-1 | Векторы NIST: пустая строка, `abc`, 448 бит, 896 бит, миллион `a` | `test_sha256.py`, `test_sha3_256.py` |
| TEST-2 | Хеш пустого входа (класс и CLI) | `test_sha256.py`, `test_sha3_256.py`, `test_dgst_cli.py` |
| TEST-3 | Сверка с `sha256sum` / `sha3sum` (пропускается, если утилит нет) | `test_dgst_cli.py` |
| TEST-5 | Лавинный эффект: замена символа и перебор однобитных изменений | `test_hash_avalanche.py` |
| HASH-4/5, IO-2 | Хеширование порциями, многопорционный файл, совпадение с `hashlib` | все четыре файла |
| CLI-3, CLI-4, CLI-5, IO-3, IO-4 | Формат вывода, `--output`, запрет аргументов шифрования, ошибки | `test_dgst_cli.py` |

Результат запуска (`pytest -q`, все тесты проекта):

```text
.......................................................s.......................................ss.......................................................................... [ 27%]
..............ssssss....................................................................................................................................................... [ 54%] 
...........................................................s............................................................................................................... [ 81%] 
......................................................................................................s.............                                                        [100%] 
618 passed, 11 skipped in 336.62s (0:05:36)
```

Три теста пропущены (символы `s` в выводе):

- `test_interoperability_with_sha256sum` и `test_interoperability_with_sha3sum` в `tests/integration/test_dgst_cli.py`: в Windows нет утилит `sha256sum` и `sha3sum`. Эта сверка выполнена отдельно в WSL (раздел 4.2);
- `test_hash_stream_processes_file_larger_than_1gb` в `tests/unit/test_sha256.py`: большой тест запускается только при `CRYPTOCORE_RUN_LARGE_HASH_TEST=1` и занимает около 79 минут. Файл больше 1 ГБ проверяется скриптом `scripts/large_file_test.py` (раздел 4.3).

### 4.2. Сверка результатов хеширования (TEST-3)

Тестовый файл:

```powershell
Set-Content -Path file.txt -Value "hello"
```

SHA-256 сверяется с `Get-FileHash`, SHA3-256 с `hashlib`:

```powershell
cryptocore dgst --algorithm sha256 --input file.txt
Get-FileHash file.txt -Algorithm SHA256

cryptocore dgst --algorithm sha3-256 --input file.txt
python -c "import hashlib,sys; print(hashlib.sha3_256(open(sys.argv[1],'rb').read()).hexdigest())" file.txt
```

Результат запуска:

```text
Проверка SHA-256:

cd2eca3535741f27a8ae40c31b0c41d4057a7a7b912b33b9aed86485d1c84676  file.txt

Get-FileHash:
CD2ECA3535741F27A8AE40C31B0C41D4057A7A7B912B33B9AED86485D1C84676

Проверка SHA3-256:

7a5e1be0535111a63ac42e739b8aa5f28f66109b683e32f18f92c99234b82c64  file.txt

hashlib:
7a5e1be0535111a63ac42e739b8aa5f28f66109b683e32f18f92c99234b82c64
```

Вывод: результаты SHA-256 совпадают с `Get-FileHash`, результаты SHA3-256 с `hashlib`.

Сверка с системными утилитами. Команда `cryptocore` установлена в окружении Windows, а `sha256sum` и `openssl` работают в WSL, поэтому сначала хеши проекта считаются в PowerShell, затем сверяются в WSL на том же файле `file.txt`. Утилита `sha3sum` в используемой системе не поддерживает ключ `-a 256` (установлена другая программа с таким именем), поэтому SHA3-256 сверяется с `openssl dgst -sha3-256`.

**Шаг 1. PowerShell** (в папке проекта):

```powershell
cryptocore dgst --algorithm sha256 --input file.txt --output my_hash.txt
cryptocore dgst --algorithm sha3-256 --input file.txt --output my_sha3.txt
```

Параметр `--output` используется вместо перенаправления `>`: в Windows PowerShell 5.1 оператор `>` пишет файл в UTF-16, из-за чего `diff` показал бы ложные различия.

**Шаг 2. WSL** (та же папка, диск `C:` доступен как `/mnt/c`):

```bash
sha256sum file.txt > system_hash.txt
[ -s my_hash.txt ] && diff my_hash.txt system_hash.txt && echo "OK: SHA-256 совпадает"

openssl dgst -sha3-256 file.txt | sed 's/.*= //' > system_sha3.txt
[ -s my_sha3.txt ] && diff <(cut -d' ' -f1 my_sha3.txt) system_sha3.txt && echo "OK: SHA3-256 совпадает"
```

Проверка `[ -s файл ]` не даёт вывести «OK», если файл с хешем проекта пуст или не создан на шаге 1.

**Шаг 3. WSL**, вывод для отчёта:

```bash
cat my_hash.txt system_hash.txt my_sha3.txt system_sha3.txt
```

Результат запуска:

```text
OK: SHA-256 совпадает
OK: SHA3-256 совпадает

cd2eca3535741f27a8ae40c31b0c41d4057a7a7b912b33b9aed86485d1c84676  file.txt
cd2eca3535741f27a8ae40c31b0c41d4057a7a7b912b33b9aed86485d1c84676  file.txt
7a5e1be0535111a63ac42e739b8aa5f28f66109b683e32f18f92c99234b82c64  file.txt
7a5e1be0535111a63ac42e739b8aa5f28f66109b683e32f18f92c99234b82c64
```

### 4.3. Проверка потоковой обработки и большого файла (TEST-4)

Скрипт `scripts/large_file_test.py` создаёт случайный файл, считает эталон через `hashlib` по мере записи, затем хеширует файл реализацией проекта порциями по 8192 байта (`CHUNK_SIZE`) и сравнивает результаты. Память при этом не зависит от размера файла.

Предварительный прогон на файле 10 МБ (SHA-256):

```powershell
python scripts/large_file_test.py --algorithm sha256 --size-mb 10
```

Результат запуска:
```text
Создаю файл 10 МБ: C:\Users\TECHPR~1.RU\AppData\Local\Temp\cryptocore_large_test.bin
Размер файла: 10485760 байт (0.01 ГиБ)
Эталон (hashlib): d240ad6d9bc3d7f91d36f92174e59b3db26ae2f42a441dac8d72107e6a6def62
Считаю sha256 реализацией проекта (порции по 8192 байт)...
Результат:        d240ad6d9bc3d7f91d36f92174e59b3db26ae2f42a441dac8d72107e6a6def62
Время: 37.0 с, скорость: 0.27 МБ/с
OK: хеши совпадают.
```

Основной прогон на файле больше 1 ГБ (SHA-256):

```powershell
python scripts/large_file_test.py --algorithm sha256 --size-mb 1100
```

Фактическая скорость на этом компьютере составила около 0,23 МБ/с, поэтому прогон занял около 79 минут (4718,6 с). Файл 1100 МБ (1 153 433 600 байт, 1.07 ГиБ) создаётся во временной папке и удаляется после проверки.

Результат запуска:

```text
Создаю файл 1100 МБ: C:\Users\TECHPR~1.RU\AppData\Local\Temp\cryptocore_large_test.bin
Размер файла: 1153433600 байт (1.07 ГиБ)
Эталон (hashlib): a9d8c7fd5993fd819c8d03f7dbe101636250d16587d835da36b7a6a1cde1ca16
Считаю sha256 реализацией проекта (порции по 8192 байт)...
Результат:        a9d8c7fd5993fd819c8d03f7dbe101636250d16587d835da36b7a6a1cde1ca16
Время: 4718.6 с, скорость: 0.23 МБ/с
OK: хеши совпадают.
```

Для SHA3-256 большой файл отдельно не прогонялся: логика чтения порциями общая для обоих алгоритмов (`hash_stream`, `BlockHash.update`), а границы блоков SHA3-256 покрыты тестами `test_matches_hashlib_for_all_padding_boundaries` и `test_chunked_update_equals_single_update`.

### 4.4. Производительность (TEST-6)

```powershell
python scripts/benchmark_hash.py --sizes 1 5 10
```

Результат запуска (Windows, Python из `.venv`; данные случайные, чтение порциями по 8192 байта):

| Алгоритм | Размер, МБ | CryptoCore, с | CryptoCore, МБ/с | hashlib, с | Медленнее в |
|---|---|---|---|---|---|
| sha256 | 1 | 3.96 | 0.25 | 0.0010 | 3,889x |
| sha256 | 5 | 19.71 | 0.25 | 0.0039 | 5,055x |
| sha256 | 10 | 35.53 | 0.28 | 0.0072 | 4,909x |
| sha3-256 | 1 | 2.69 | 0.37 | 0.0029 | 934x |
| sha3-256 | 5 | 13.12 | 0.38 | 0.0144 | 910x |
| sha3-256 | 10 | 26.87 | 0.37 | 0.0287 | 937x |

Вывод: реализация на чистом Python держит примерно 0,25–0,28 МБ/с для SHA-256 и около 0,37 МБ/с для SHA3-256. `hashlib` (оптимизированный код на C) быстрее примерно в 4000–5000 раз для SHA-256 и в 900–940 раз для SHA3-256. Скорость почти не зависит от размера данных, то есть время растёт линейно, как и должно при потоковой обработке. Разница ожидаема и на корректность результата не влияет. Сравнение выполнено с `hashlib`, а не с `sha256sum`; абсолютные значения зависят от компьютера.

## 5. Аутентификация сообщений: HMAC и AES-CMAC 

### 5.1. Автоматические тесты

```powershell
pytest -q tests/unit/test_hmac_vectors.py tests/integration/test_hmac_cli.py tests/unit/test_cmac.py
```

| Требование | Что проверяется | Где |
|---|---|---|
| TEST-1 | векторы RFC 4231 (случаи 1–4, а также 6 и 7 с ключом 131 байт) | `test_hmac_vectors.py::test_rfc_4231` |
| TEST-2 | `--verify` принимает MAC, созданный самой программой | `test_hmac_cli.py::test_verify_success` |
| TEST-3 | изменение одного бита файла → код 1 | `test_hmac_cli.py::test_tamper_detection_file` |
| TEST-4 | другой ключ → код 1 | `test_hmac_cli.py::test_tamper_detection_key` |
| TEST-5 | ключи 16, 64, 100 байт (и 0–200 против стандартного `hmac`) | `test_key_sizes`, `test_matches_stdlib_for_all_key_sizes` |
| TEST-6 | пустой файл | `test_empty_file`, `test_empty_message` |
| TEST-7 | постоянная память при потоковой обработке | `test_streaming_memory_is_constant`, `scripts/large_file_hmac_test.py` |
| TEST-8 | AES-CMAC, векторы NIST SP 800-38B (пустое, 16, 40, 64 байта) и подключи | `test_cmac.py` |

Дополнительно: сверка со стандартным `hmac` для SHA-256 и SHA3-256, потоковый и разовый расчёт совпадают, гибкий разбор файла `--verify` (регистр, BOM, UTF-16 из PowerShell, посторонние строки), ошибки CLI (нет `--key`, `--key` без `--hmac`, не-hex ключ).

Тесты CMAC используют PyCryptodome; если его нет, они пропускаются.

### 5.2. Ручная проверка (Linux / macOS / WSL)

Вектор RFC 4231 № 1:

```bash
echo -n "Hi There" > test_file.txt
cryptocore dgst --algorithm sha256 --hmac --key 0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b --input test_file.txt
# b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7  test_file.txt
```

Сверка с OpenSSL:

```bash
KEY=00112233445566778899aabbccddeeff
cryptocore dgst --algorithm sha256 --hmac --key $KEY --input file.txt
openssl dgst -sha256 -mac HMAC -macopt hexkey:$KEY file.txt
# значения MAC должны совпасть
```

Подмена файла:

```bash
echo "original content" > file.txt
cryptocore dgst --algorithm sha256 --hmac --key $KEY --input file.txt --output original_hmac.txt
cryptocore dgst --algorithm sha256 --hmac --key $KEY --input file.txt --verify original_hmac.txt; echo $?   # [OK], 0
echo "modified content" > file.txt
cryptocore dgst --algorithm sha256 --hmac --key $KEY --input file.txt --verify original_hmac.txt; echo $?   # [ERROR], 1
```

Эквивалент в PowerShell: `$LASTEXITCODE` вместо `$?`.

### 5.3. HMAC на большом файле (TEST-7)

```powershell
python scripts/large_file_hmac_test.py --size-mb 2                          # с замером памяти
python scripts/large_file_hmac_test.py --size-mb 1100 --no-memory-trace     # файл больше 1 ГБ
```

Ожидается `OK: HMAC совпадает`. Замер памяти (`tracemalloc`) показал пик около 27 КиБ при любом размере файла, но он замедляет расчёт в десятки раз, поэтому для больших файлов его отключают. Скорость около 0,25 МБ/с.

---

## 6. Аутентифицированное шифрование: GCM и Encrypt-then-MAC 

### 6.1. Автоматические тесты

```powershell
pytest -q tests/unit/test_gcm.py tests/unit/test_gcm_security.py tests/integration/test_gcm_cli.py
```

| Требование | Что проверяется | Где |
|---|---|---|
| TEST-1 | векторы NIST/McGrew-Viega (Test Cases 1–4: пустое сообщение, 16 нулевых байт, 64 байта, 60 байт с AAD), сетка длин сообщения и AAD (0…1000, границы блока 15/16/17), nonce других длин, ключи 128/192/256 | `test_gcm.py` |
| TEST-2 | круговой тест для длин 0…70000 байт | `test_gcm.py`, `test_gcm_cli.py` |
| TEST-3 | неверный/отсутствующий/лишний AAD: исключение, нет результата, CLI → код 1, файла нет | `test_gcm_security.py`, `test_gcm_cli.py` |
| TEST-4 | переворот **каждого** бита nonce, шифртекста и тега; усечение и добавление байтов | `test_gcm_security.py`, `test_gcm_cli.py` |
| TEST-5 | 1000 nonce — все различны (и для новых объектов, и для одного объекта при повторных `encrypt`); явный nonce нельзя использовать дважды | `test_gcm.py` |
| TEST-6 | пустой AAD = отсутствие AAD; пустое сообщение | `test_gcm.py`, `test_gcm_cli.py` |
| TEST-7 | AAD порциями 1…4096 байт, из файла, генератор на 3 МиБ даёт тот же результат, что целиком | `test_gcm.py` |
| TEST-8 | обмен данными в обе стороны с `AES.MODE_GCM` из PyCryptodome; побайтовое совпадение с OpenSSL (через `cryptography`, который вызывает OpenSSL) на сетке длин текста и AAD | `test_gcm.py` |
| TEST-9 | Encrypt-then-MAC: круговой тест, неверный AAD, переворот каждого бита, разделение ключей, уникальность IV | `test_gcm_security.py` |

**Про OpenSSL (TEST-8).** Команда `openssl enc -aes-128-gcm ...` из задания в современных версиях OpenSSL не работает: утилита `enc` не поддерживает AEAD-шифры и отвечает `enc: AEAD ciphers not supported`. Поэтому интероперабельность проверяется через Python-библиотеку `cryptography` — она использует реализацию GCM из самого OpenSSL. Тест `test_matches_openssl_via_cryptography` сравнивает результат `nonce ∥ шифртекст ∥ тег` побайтово и расшифровывает чужие данные нашим кодом; без установленной `cryptography` он пропускается (`pip install -r requirements-dev.txt`).

Дополнительно проверяется GF(2^128): единичный элемент, коммутативность, редукция по `x^128 + x^7 + x^2 + x + 1`, совпадение табличного умножения с побитовым.

### 6.2. Ручная проверка (Linux / macOS / WSL)

```bash
KEY=00112233445566778899aabbccddeeff
echo -n "Hello GCM world" > test_input.txt

# круговой тест с AAD
cryptocore --algorithm aes --mode gcm --encrypt --key $KEY --input test_input.txt --output test_output.bin --aad aabbccddeeff
cryptocore --algorithm aes --mode gcm --decrypt --key $KEY --input test_output.bin --output decrypted.txt --aad aabbccddeeff
cmp test_input.txt decrypted.txt && echo OK

# неверный AAD -> [ERROR], код 1, файла нет
rm -f should_fail.txt
cryptocore --algorithm aes --mode gcm --decrypt --key $KEY --input test_output.bin --output should_fail.txt --aad deadbeef; echo $?
ls should_fail.txt   # No such file or directory

# AAD, не являющийся HEX (пример `wrongaad123` из задания): ошибка формата, код 1, файла нет
cryptocore --algorithm aes --mode gcm --decrypt --key $KEY --input test_output.bin --output should_fail.txt --aad wrongaad123; echo $?
ls should_fail.txt   # No such file or directory

# подмена шифртекста (байт 20 — внутри шифртекста)
cp test_output.bin tampered.bin
printf '\x58' | dd of=tampered.bin bs=1 seek=20 count=1 conv=notrunc
cryptocore --algorithm aes --mode gcm --decrypt --key $KEY --input tampered.bin --output should_fail.txt --aad aabbccddeeff; echo $?
ls should_fail.txt   # No such file or directory

# формат: 12 + 15 + 16 = 43 байта
stat -c %s test_output.bin
```

Фиксированный nonce (только для тестов) и сверка с вектором NIST (Test Case 2: ключ и nonce из нулей, 16 нулевых байт → шифртекст `0388dace60b6a392f328c2b971b2fe78`, тег `ab6e47d42cec13bdf53a67b21257bddf`):

```bash
head -c 16 /dev/zero > zero16.bin
cryptocore --algorithm aes --mode gcm --encrypt --key 00000000000000000000000000000000 --nonce 000000000000000000000000 --input zero16.bin --output zero16.gcm
xxd -p zero16.gcm | tr -d '\n'; echo
# 000000000000000000000000 0388dace60b6a392f328c2b971b2fe78 ab6e47d42cec13bdf53a67b21257bddf
# (nonce, шифртекст и тег идут подряд, без пробелов; пробелы добавлены для наглядности)
```

### 6.3. Производительность

Реализация на чистом Python (GHASH и CTR-блоки без внешних библиотек, кроме блочной операции AES) обрабатывает порядка 8–9 МБ/с на 2 МиБ данных (повторный замер: 8,2 МиБ/с на шифровании и 8,9 МиБ/с на расшифровании; на другой машине значение будет иным). Время растёт линейно с размером данных.

---

## 7. Вывод ключей: PBKDF2 и иерархия ключей 

### 7.1. Автоматические тесты

```powershell
pytest -q tests/unit/test_pbkdf2.py tests/unit/test_hkdf.py tests/integration/test_derive_cli.py
```

| Требование | Что проверяется | Где |
|---|---|---|
| TEST-1 | входы векторов RFC 6070 (`password`/`salt`, 1, 2 и 4096 итераций, длинные пароль и соль, нулевые байты) для HMAC-SHA256; независимые векторы RFC 7914 (`passwd`/`salt`, 1 итерация, 64 байта; `Password`/`NaCl`, 80 000 итераций — по запросу, см. 7.2); вектор через CLI | `test_pbkdf2.py::test_rfc_6070_inputs_with_hmac_sha256`, `test_rfc_7914_vectors`, `test_derive_cli.py` |
| TEST-2 | одни и те же параметры дают один и тот же результат (библиотека и CLI) | `test_same_parameters_give_same_result`, `test_same_parameters_same_output` |
| TEST-3 | длины ключа 1…100 байт: ровно запрошенная длина и совпадение с `hashlib`; короткий ключ — префикс длинного | `test_every_length_from_1_to_100`, `test_shorter_key_is_prefix_of_longer_key` |
| TEST-4 | совпадение с `openssl kdf` (4 набора параметров, через библиотеку и через CLI); пропускается, если OpenSSL нет или он старше 3.0 | `test_matches_openssl_kdf`, `test_cli_output_matches_openssl_kdf` |
| TEST-5 | `derive_key` детерминирован; значение совпадает с `HMAC(master, context ∥ INT_32_BE(i))` стандартной библиотеки | `test_hkdf.py::test_deterministic_output`, `test_formula_is_hmac_of_context_and_counter` |
| TEST-6 | разные контексты дают разные ключи; доля совпавших битов у ключей соседних контекстов около 50% | `test_context_separation`, `test_different_contexts_look_independent` |
| TEST-7 | 1000 вызовов генератора соли — все различны, длина 16 байт, доля единичных битов около 50%; соль в нескольких запусках CLI различна | `test_derive_cli.py::test_1000_generated_salts_are_unique`, `test_random_salt_is_16_bytes_and_differs_between_runs` |
| TEST-8 | время при 10 000 / 100 000 / 1 000 000 итераций | `scripts/benchmark_pbkdf2.py` (см. 7.4) |

Дополнительно проверяется:

- **KDF-3:** пароли длиной 0, 1, 16, 63, 64, 65, 100, 1000 байт × соли длиной 0, 1, 8, 16, 55, 56, 64, 200 байт (границы блока SHA-256 и дополнения) совпадают с `hashlib`; случайные параметры;
- **две реализации:** быстрое ядро цикла и прямолинейная реализация по формулам RFC на классе `HMAC` дают одинаковый результат; первый блок `U_1` совпадает с `HMAC(P, S ∥ INT_32_BE(1))`; ядро, стартуя с `HMAC.midstates`, считает HMAC верно;
- **аргументы и типы:** `iterations` и `length` — целые ≥ 1, `bool` не принимается; строки и `bytes`/`bytearray`/`memoryview`;
- **CLI:** формат `KEY_HEX SALT_HEX`, значения по умолчанию (100 000 итераций, 32 байта), `--output` пишет сырые байты без соли и не печатает ключ, права файла `0600`, пароль из переменной окружения / файла / stdin (один завершающий перевод строки отбрасывается), взаимоисключение источников пароля, текстовая соль, пустая соль, предупреждения (короткая соль, мало итераций), коды возврата;
- **IO-4:** буфер пароля обнуляется после вывода ключа и при ошибке;
- **STR-1:** `dgst` и шифрование по-прежнему работают через общий `cli_parser`.

### 7.2. Про векторы RFC 6070 и HMAC-SHA256

В задании требуется PBKDF2 на **HMAC-SHA256** и приведены «ожидаемые» значения `0c60c80f961f0e71f3a9b524af6012062fe037a6` (1 итерация) и `ea6c014dc72d6f8ccd1ed92ace1d41f0d8de8957` (2 итерации). Это векторы RFC 6070, а RFC 6070 описывает PBKDF2 с **HMAC-SHA1**: при HMAC-SHA256 те же входы дают другие значения. Поэтому тесты используют входы RFC 6070 с эталоном для SHA-256, а корректность подтверждается тремя независимыми источниками:

| Вход | Результат HMAC-SHA256 |
|---|---|
| `password` / `salt`, 1 итерация, 20 байт | `120fb6cffcf8b32c43e7225256c4f837a86548c9` |
| `password` / `salt`, 2 итерации, 20 байт | `ae4d0c95af6b46d32d0adff928f06dd02a303f8e` |
| `password` / `salt`, 4096 итераций, 20 байт | `c5e478d59288c841aa530db6845c4c8d962893a0` |
| `passwordPASSWORDpassword` / `saltSALT…salt`, 4096, 25 байт | `348c89dbcbd32b2f32d814b8116e84cf2b17347ebc1800181c` |

1. `hashlib.pbkdf2_hmac('sha256', …)` и OpenSSL (`openssl kdf`) выдают те же значения;
2. векторы RFC 7914, раздел 11 (`passwd`/`salt`, `Password`/`NaCl`) — стандартные значения PBKDF2-HMAC-SHA-256;
3. реализация сверяется с `hashlib` на сотнях случайных параметров.

Вектор RFC 6070 с 16 777 216 итераций не запускается: на чистом Python это около 30 минут. Тест RFC 7914 с 80 000 итераций (около 17 с) включается переменной окружения:

```powershell
$env:CRYPTOCORE_RUN_SLOW_KDF_TESTS="1"
pytest -q tests/unit/test_pbkdf2.py
```

### 7.3. Ручная проверка (Linux / macOS / WSL)

Входы RFC 6070 (результат для HMAC-SHA256, см. 7.2):

```bash
cryptocore derive --password "password" --salt 73616c74 --iterations 1 --length 20
# 120fb6cffcf8b32c43e7225256c4f837a86548c9 73616c74
cryptocore derive --password "password" --salt 73616c74 --iterations 2 --length 20
# ae4d0c95af6b46d32d0adff928f06dd02a303f8e 73616c74
```

Сверка с OpenSSL (TEST-4). В OpenSSL 3.x нужны `digest:SHA256` (иначе берётся SHA-1) и `hexsalt` (параметр `salt` принимает соль как текст); вывод OpenSSL — заглавные hex-пары через двоеточие и пустая строка:

```bash
cryptocore derive --password test --salt 1234567890abcdef --iterations 1000 --length 32 | cut -d' ' -f1 > my_output.txt
openssl kdf -keylen 32 -kdfopt digest:SHA256 -kdfopt pass:test -kdfopt hexsalt:1234567890abcdef -kdfopt iter:1000 PBKDF2 | tr -d ':' | tr 'A-F' 'a-f' | sed '/^$/d' > openssl_output.txt
diff my_output.txt openssl_output.txt && echo "OK: совпадает с OpenSSL"
```

Иерархия ключей (TEST-5, TEST-6):

```bash
python -c "
from cryptocore.kdf import derive_key
master = b'0' * 32
key1 = derive_key(master, 'encryption', 32)
key2 = derive_key(master, 'authentication', 32)
print(f'Key1: {key1.hex()}')
print(f'Key2: {key2.hex()}')
print(f'Different: {key1 != key2}')
"
# Key1: bd40f17beb04b988460ad2588d2b4072b75406352d1c43cf03e98cf9f48ddab5
# Key2: 170cf635bf7ca5297e60ee803662dd1f51aaf50a3fd7b868cbd000c9c44445e7
# Different: True
```

Случайная соль (TEST-7), 100 запусков CLI, повторов быть не должно:

```bash
for i in $(seq 1 100); do cryptocore derive --password x --iterations 1 2>/dev/null | cut -d' ' -f2; done | sort | uniq -d | wc -l
# 0
```

Ключ в файл (IO-3): сырые 32 байта, соли в файле нет:

```bash
cryptocore derive --password app_key --salt fixedappsalt --iterations 10000 --length 32 --output app.key
# Предупреждение (stderr): соль не является HEX ...
# [INFO] Key saved to app.key (32 bytes), salt: 666978656461707073616c74
stat -c %s app.key        # 32
```

### 7.4. Производительность (TEST-8)

```bash
python scripts/benchmark_pbkdf2.py
```

Результат запуска (Linux, Intel Xeon 2.3 ГГц, Python 3.12.3, один поток; пароль 18 байт, соль 16 байт, ключ 32 байта):

| Итераций | CryptoCore, с | мкс на итерацию | hashlib, с | Медленнее в | Совпадение с hashlib |
|---|---|---|---|---|---|
| 10 000 | 1,02 | 102 | 0,0021 | 495x | да |
| 100 000 | 10,63 | 106 | 0,0200 | 533x | да |
| 1 000 000 | 103,92 | 104 | 0,1917 | 542x | да |

Вывод: время растёт линейно с числом итераций (около 100 мкс на итерацию); 1 000 000 итераций выполняются меньше чем за две минуты, результат во всех случаях совпал с `hashlib`. Реализация на чистом Python примерно в 500 раз медленнее `hashlib` (код на C). Для сравнения: прямолинейный цикл на классе `HMAC` (три сжатия SHA-256 на итерацию, измерено отдельно) занимает около 257 мкс на итерацию, то есть более 4 минут на 1 000 000 итераций; предвычисление состояний после блоков ключа и раскрытое ядро ускоряют вычисление примерно в 2,5 раза. Абсолютные значения зависят от компьютера.
