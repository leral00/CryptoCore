"""Подкоманда ``cryptocore derive``: PBKDF2-HMAC-SHA256 из пароля.

Пароль можно передать строкой, из файла/stdin или из переменной окружения.
Буфер пароля после использования затирается (best effort).
"""

from __future__ import annotations

import argparse
import os
import sys

from .csprng import CSPRNGError, generate_random_bytes
from .file_io import write_binary_file_atomic
from .kdf import pbkdf2_hmac_sha256

DEFAULT_ITERATIONS = 100_000
DEFAULT_LENGTH = 32
SALT_SIZE = 16

MIN_RECOMMENDED_ITERATIONS = 10_000
MIN_RECOMMENDED_SALT_BYTES = 8

ALGORITHMS = ("pbkdf2",)


def build_derive_parser() -> argparse.ArgumentParser:
    """Строит парсер подкоманды ``derive``.

    Returns:
        argparse.ArgumentParser.
    """
    parser = argparse.ArgumentParser(
        prog="cryptocore derive",
        description=(
            "Вывод ключа из пароля: PBKDF2-HMAC-SHA256 (RFC 8018). "
            "Результат: 'KEY_HEX SALT_HEX' в stdout."
        ),
    )

    source = parser.add_mutually_exclusive_group(required=True)

    source.add_argument(
        "--password",
        help=(
            "Пароль строкой. Символы, значимые для оболочки, заключайте в кавычки. "
            "Небезопасно: пароль виден в списке процессов и истории команд."
        ),
    )

    source.add_argument(
        "--password-file",
        metavar="FILE",
        help=(
            "Прочитать пароль из файла (один завершающий перевод строки отбрасывается). "
            "'-' — читать из stdin."
        ),
    )

    source.add_argument(
        "--password-env",
        metavar="VAR",
        help="Прочитать пароль из переменной окружения VAR.",
    )

    parser.add_argument(
        "--salt",
        help=(
            "Соль в HEX-формате. Если не указана, генерируется случайная соль "
            f"({SALT_SIZE} байт). Значение, не являющееся HEX чётной длины, "
            "используется как текст UTF-8 (с предупреждением)."
        ),
    )

    parser.add_argument(
        "--iterations",
        type=int,
        default=DEFAULT_ITERATIONS,
        help=f"Число итераций (по умолчанию {DEFAULT_ITERATIONS}).",
    )

    parser.add_argument(
        "--length",
        type=int,
        default=DEFAULT_LENGTH,
        help=f"Длина ключа в байтах (по умолчанию {DEFAULT_LENGTH}).",
    )

    parser.add_argument(
        "--algorithm",
        choices=ALGORITHMS,
        default="pbkdf2",
        help="Алгоритм вывода ключа (пока только pbkdf2).",
    )

    parser.add_argument(
        "--output",
        metavar="FILE",
        help=(
            "Записать ключ в файл как сырые байты (не HEX; соль в файл не пишется). "
            "В stdout тогда выводится только информационная строка с солью."
        ),
    )

    return parser


def generate_salt() -> bytes:
    """Генерирует случайную соль.

    Returns:
        bytes: 16 байт.
    """
    return generate_random_bytes(SALT_SIZE)


def parse_salt_argument(text: str):
    """Разбирает значение --salt.

    Args:
        text: HEX чётной длины либо произвольный текст.

    Returns:
        tuple[bytes, bool]: соль и признак того, что она взята как текст UTF-8.

    Raises:
        ValueError: пустая соль.
    """
    if text == "":
        raise ValueError(
            "Соль не может быть пустой. Чтобы получить случайную соль, "
            "не указывайте --salt."
        )

    if len(text) % 2 == 0 and all(c in "0123456789abcdefABCDEF" for c in text):
        return bytes.fromhex(text), False

    return text.encode("utf-8"), True


def read_password(args) -> bytearray:
    """Читает пароль из аргумента, переменной окружения, файла или stdin.

    Args:
        args: разобранные аргументы.

    Returns:
        bytearray: пароль (изменяемый буфер, чтобы его можно было затереть).

    Raises:
        ValueError: переменная не задана или пароль не кодируется в UTF-8.
        OSError: файл с паролем недоступен.
    """
    if args.password is not None:
        try:
            return bytearray(args.password.encode("utf-8"))
        except UnicodeEncodeError:
            raise ValueError("Пароль не удаётся закодировать в UTF-8.")

    if args.password_env is not None:
        value = os.environ.get(args.password_env)

        if value is None:
            raise ValueError(f"Переменная окружения '{args.password_env}' не задана.")

        try:
            return bytearray(value.encode("utf-8"))
        except UnicodeEncodeError:
            raise ValueError("Пароль не удаётся закодировать в UTF-8.")

    path = args.password_file

    try:
        if path == "-":
            raw = sys.stdin.buffer.read()
        else:
            with open(path, "rb") as file:
                raw = file.read()
    except FileNotFoundError:
        raise OSError(f"Файл с паролем не найден: {path}")
    except PermissionError:
        raise OSError(f"Нет доступа к файлу с паролем: {path}")
    except OSError as error:
        raise OSError(f"Не удалось прочитать файл с паролем '{path}': {error}")

    if raw.endswith(b"\r\n"):
        raw = raw[:-2]
    elif raw.endswith(b"\n"):
        raw = raw[:-1]

    return bytearray(raw)


def _wipe(buffer: bytearray) -> None:
    """Затирает буфер нулями (best effort: копии в памяти интерпретатора не контролируются)."""
    for index in range(len(buffer)):
        buffer[index] = 0


def validate(args) -> None:
    """Проверяет числовые параметры.

    Raises:
        ValueError: итераций или длины меньше 1.
    """
    if args.iterations < 1:
        raise ValueError("Число итераций должно быть не меньше 1.")

    if args.length < 1:
        raise ValueError("Длина ключа должна быть не меньше 1 байта.")


def run_derive(argv) -> int:
    """Выполняет подкоманду ``derive``.

    Args:
        argv: список аргументов после слова ``derive``.

    Returns:
        int: 0 при успехе, 1 при ошибке.
    """
    parser = build_derive_parser()
    args = parser.parse_args(argv)

    password = None

    try:
        validate(args)

        if args.salt is not None:
            salt, was_text = parse_salt_argument(args.salt)

            if was_text:
                print(
                    "Предупреждение: соль не является HEX и используется как текст UTF-8. "
                    f"Фактическая соль (HEX): {salt.hex()}",
                    file=sys.stderr,
                )
        else:
            salt = generate_salt()

        password = read_password(args)
        args.password = None

        if args.iterations < MIN_RECOMMENDED_ITERATIONS:
            print(
                f"Предупреждение: малое число итераций ({args.iterations}). Для защиты "
                "паролей используйте не менее 100 000 (OWASP: 600 000 для "
                "PBKDF2-HMAC-SHA256).",
                file=sys.stderr,
            )

        if len(salt) < MIN_RECOMMENDED_SALT_BYTES:
            print(
                f"Предупреждение: короткая соль ({len(salt)} байт). Рекомендуется "
                f"не менее {MIN_RECOMMENDED_SALT_BYTES} байт, лучше 16.",
                file=sys.stderr,
            )

        if len(password) == 0:
            print("Предупреждение: пароль пуст.", file=sys.stderr)

        key = pbkdf2_hmac_sha256(password, salt, args.iterations, args.length)

    except (ValueError, OSError, CSPRNGError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 1
    finally:
        if password is not None:
            _wipe(password)

    if args.output:
        try:
            write_binary_file_atomic(args.output, key)
        except OSError as error:
            print(f"Ошибка: {error}", file=sys.stderr)
            return 1

        print(f"[INFO] Key saved to {args.output} ({len(key)} bytes), salt: {salt.hex()}")
        return 0

    print(f"{key.hex()} {salt.hex()}")
    return 0
