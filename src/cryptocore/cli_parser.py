"""Точка входа командной строки ``cryptocore``.

Подкоманды: шифрование/расшифрование файлов (основной режим), ``dgst``
(хеши, HMAC, CMAC) и ``derive`` (вывод ключей из пароля).
Код возврата: 0 — успех, 1 — ошибка (в том числе провал аутентификации).
"""

from __future__ import annotations
import argparse
import sys

from .derive_cli import run_derive
from .dgst_cli import run_dgst
from .csprng import CSPRNGError, generate_key, generate_random_bytes
from .aead import AuthenticationError, EncryptThenMAC
from .file_io import read_binary_file, write_binary_file, write_binary_file_atomic
from .modes.gcm import GCM, NONCE_SIZE as GCM_NONCE_SIZE
from .modes.ecb import decrypt_ecb, encrypt_ecb
from .modes.cbc import decrypt_cbc, encrypt_cbc
from .modes.cfb import decrypt_cfb, encrypt_cfb
from .modes.ofb import decrypt_ofb, encrypt_ofb
from .modes.ctr import decrypt_ctr, encrypt_ctr


def build_parser() -> argparse.ArgumentParser:
    """Строит парсер аргументов основной команды шифрования.

    Returns:
        argparse.ArgumentParser: парсер с параметрами --algorithm, --mode,
        --encrypt/--decrypt, --key, --iv, --aad, --input, --output.
    """
    parser = argparse.ArgumentParser(
        prog="cryptocore",
        description="AES-128 encryption/decryption tool.",
        epilog=(
            "Вычисление хеша файла: cryptocore dgst --algorithm "
            "{sha256,sha3-256} --input FILE (подробнее: cryptocore dgst --help). "
            "Вывод ключа из пароля: cryptocore derive --password PASSWORD "
            "(подробнее: cryptocore derive --help)."
        )
    )

    parser.add_argument(
        "--algorithm",
        required=True,
        choices=["aes"],
        help="Алгоритм шифрования."
    )

    parser.add_argument(
        "--mode",
        required=True,
        choices=["ecb", "cbc", "cfb", "ofb", "ctr", "gcm", "etm"],
        help=(
            "Режим работы AES. gcm — AES-GCM (AEAD), etm — Encrypt-then-MAC "
            "(AES-CTR + HMAC-SHA256)."
        )
    )

    operation = parser.add_mutually_exclusive_group(required=True)

    operation.add_argument(
        "--encrypt",
        action="store_true",
        help="Зашифровать входной файл."
    )

    operation.add_argument(
        "--decrypt",
        action="store_true",
        help="Расшифровать входной файл."
    )

    parser.add_argument(
        "--key",
        help=(
            "AES-128 ключ в HEX-формате, ровно 32 символа. "
            "Обязателен при расшифровании. При шифровании, если не указан, "
            "генерируется случайный ключ и выводится в stdout."
        )
    )

    parser.add_argument(
        "--iv",
        "--nonce",
        dest="iv",
        help=(
            "IV (или nonce для gcm) в HEX-формате. Используется при расшифровке; "
            "при шифровании разрешён только для gcm (фиксированный nonce для "
            "тестов, 24 hex-символа)."
        )
    )

    parser.add_argument(
        "--aad",
        help=(
            "Ассоциированные данные (AAD) в HEX-формате для режимов gcm и etm. "
            "Необязательны: без параметра AAD пустые."
        )
    )

    parser.add_argument(
        "--input",
        required=True,
        dest="input_file",
        help="Путь к входному файлу."
    )

    parser.add_argument(
        "--output",
        dest="output_file",
        help="Путь к выходному файлу."
    )

    return parser


def parse_key(key_text: str) -> bytes:
    """Разбирает 128-битный ключ из HEX-строки.

    Args:
        key_text: ровно 32 hex-символа.

    Returns:
        bytes: ключ, 16 байт.

    Raises:
        ValueError: неверная длина или не HEX.
    """
    if len(key_text) != 32:
        raise ValueError(
            "Ключ AES-128 должен содержать ровно 32 шестнадцатеричных символа."
        )

    try:
        key = bytes.fromhex(key_text)
    except ValueError:
        raise ValueError("Ключ должен быть указан в HEX-формате.")

    if len(key) != 16:
        raise ValueError("Ключ AES-128 должен иметь размер 16 байт.")

    return key


def is_weak_key(key: bytes) -> bool:
    """Эвристически определяет слабый ключ (одинаковые или последовательные байты).

    Args:
        key: ключ.

    Returns:
        bool: True, если ключ выглядит слабым.
    """
    if len(set(key)) == 1:
        return True

    ascending = all(
        (key[i + 1] - key[i]) % 256 == 1 for i in range(len(key) - 1)
    )
    descending = all(
        (key[i] - key[i + 1]) % 256 == 1 for i in range(len(key) - 1)
    )

    return ascending or descending


def parse_iv(iv_text: str) -> bytes:
    """Разбирает IV из HEX-строки.

    Args:
        iv_text: ровно 32 hex-символа.

    Returns:
        bytes: IV, 16 байт.

    Raises:
        ValueError: неверная длина или не HEX.
    """
    if len(iv_text) != 32:
        raise ValueError(
            "IV должен содержать ровно 32 шестнадцатеричных символа."
        )

    try:
        iv = bytes.fromhex(iv_text)
    except ValueError:
        raise ValueError("IV должен быть указан в HEX-формате.")

    if len(iv) != 16:
        raise ValueError("IV должен иметь размер 16 байт.")

    return iv


def parse_aad(aad_text: str | None) -> bytes:
    """Разбирает AAD из HEX-строки.

    Args:
        aad_text: HEX чётной длины, пустая строка или None.

    Returns:
        bytes: AAD (пустой, если не задан).

    Raises:
        ValueError: не HEX или нечётная длина.
    """
    if aad_text is None or aad_text == "":
        return b""

    if len(aad_text) % 2 != 0 or any(
        c not in "0123456789abcdefABCDEF" for c in aad_text
    ):
        raise ValueError(
            "AAD должен быть строкой HEX чётной длины (например, aabbccddeeff)."
        )

    return bytes.fromhex(aad_text)


def parse_nonce(nonce_text: str) -> bytes:
    """Разбирает nonce GCM из HEX-строки.

    Args:
        nonce_text: ровно 24 hex-символа.

    Returns:
        bytes: nonce, 12 байт.

    Raises:
        ValueError: неверная длина или не HEX.
    """
    if len(nonce_text) != GCM_NONCE_SIZE * 2:
        raise ValueError(
            "Nonce для GCM должен содержать ровно 24 шестнадцатеричных символа (12 байт)."
        )

    try:
        return bytes.fromhex(nonce_text)
    except ValueError:
        raise ValueError("Nonce должен быть указан в HEX-формате.")


def run_aead(args, input_data: bytes, key: bytes, output_path: str, aad: bytes) -> int:
    """Выполняет шифрование/расшифрование в режимах gcm и etm и записывает результат атомарно.

    Args:
        args: разобранные аргументы командной строки.
        input_data: содержимое входного файла.
        key: ключ.
        output_path: путь выходного файла.
        aad: ассоциированные данные.

    Returns:
        int: 0 при успехе.

    Raises:
        AuthenticationError: проверка подлинности не пройдена (выходной файл не создаётся).
    """
    if args.encrypt:
        if args.mode == "gcm":
            nonce = parse_nonce(args.iv) if args.iv else None

            if nonce is not None:
                print(
                    "Предупреждение: nonce задан вручную. Повторное использование "
                    "пары (ключ, nonce) полностью ломает безопасность GCM.",
                    file=sys.stderr
                )

            result = GCM(key, nonce).encrypt(input_data, aad)
        else:
            result = EncryptThenMAC(key).encrypt(input_data, aad)

        write_binary_file_atomic(output_path, result)
        print("[SUCCESS] Encryption completed successfully")
        return 0

    if args.mode == "gcm":
        if args.iv:
            nonce = parse_nonce(args.iv)
            result = GCM(key, nonce).decrypt(nonce + input_data, aad)
        else:
            result = GCM(key).decrypt(input_data, aad)
    else:
        result = EncryptThenMAC(key).decrypt(input_data, aad)

    write_binary_file_atomic(output_path, result)
    print("[SUCCESS] Decryption completed successfully")
    return 0


def get_output_path(
    input_path: str,
    decrypt: bool,
    output_path: str | None
) -> str:
    """Определяет путь результата.

    Args:
        input_path: входной файл.
        decrypt: True для расшифрования.
        output_path: явный путь или None.

    Returns:
        str: ``output_path`` либо ``<input>.enc`` / ``<input>.dec``.
    """
    if output_path:
        return output_path

    if decrypt:
        return f"{input_path}.dec"

    return f"{input_path}.enc"


def encrypt_data(
    data: bytes,
    key: bytes,
    mode: str,
    iv: bytes
) -> bytes:
    """Шифрует данные потоковым/блочным режимом (cbc, cfb, ofb, ctr).

    Args:
        data: открытый текст.
        key: ключ, 16 байт.
        mode: имя режима.
        iv: вектор инициализации, 16 байт.

    Returns:
        bytes: шифртекст (без IV).

    Raises:
        ValueError: неизвестный режим.
    """
    if mode == "cbc":
        return encrypt_cbc(data, key, iv)

    if mode == "cfb":
        return encrypt_cfb(data, key, iv)

    if mode == "ofb":
        return encrypt_ofb(data, key, iv)

    if mode == "ctr":
        return encrypt_ctr(data, key, iv)

    raise ValueError(f"Неизвестный режим: {mode}")


def decrypt_data(
    data: bytes,
    key: bytes,
    mode: str,
    iv: bytes
) -> bytes:
    """Расшифровывает данные режимами cbc, cfb, ofb, ctr.

    Args:
        data: шифртекст (без IV).
        key: ключ, 16 байт.
        mode: имя режима.
        iv: вектор инициализации, 16 байт.

    Returns:
        bytes: открытый текст.

    Raises:
        ValueError: неизвестный режим или некорректные данные.
    """
    if mode == "cbc":
        return decrypt_cbc(data, key, iv)

    if mode == "cfb":
        return decrypt_cfb(data, key, iv)

    if mode == "ofb":
        return decrypt_ofb(data, key, iv)

    if mode == "ctr":
        return decrypt_ctr(data, key, iv)

    raise ValueError(f"Неизвестный режим: {mode}")


def main() -> int:
    """Точка входа CLI.

    Returns:
        int: код возврата (0 — успех, 1 — ошибка).
    """
    if len(sys.argv) > 1 and sys.argv[1] == "dgst":
        return run_dgst(sys.argv[2:])

    if len(sys.argv) > 1 and sys.argv[1] == "derive":
        return run_derive(sys.argv[2:])

    parser = build_parser()
    args = parser.parse_args()

    try:
        if args.key is None and args.decrypt:
            raise ValueError(
                "Для расшифрования параметр --key обязателен."
            )

        if args.encrypt and args.iv and args.mode != "gcm":
            raise ValueError(
                "--iv нельзя указывать при шифровании. "
                "IV генерируется автоматически."
            )

        if args.mode == "etm" and args.iv:
            raise ValueError(
                "Для режима etm IV хранится в файле; --iv/--nonce не поддерживается."
            )

        if args.aad is not None and args.mode not in ("gcm", "etm"):
            raise ValueError("--aad поддерживается только в режимах gcm и etm.")

        aad = parse_aad(args.aad)

        input_data = read_binary_file(args.input_file)

        output_path = get_output_path(
            args.input_file,
            args.decrypt,
            args.output_file
        )

        if args.key is not None:
            key = parse_key(args.key)

            print(
                "Предупреждение: передача ключа через командную строку "
                "может быть небезопасной.",
                file=sys.stderr
            )

            if is_weak_key(key):
                print(
                    "Предупреждение: указанный ключ выглядит слабым "
                    "(одинаковые или последовательные байты). "
                    "Используйте случайный ключ.",
                    file=sys.stderr
                )
        else:
            key = generate_key()

            print(f"[INFO] Generated random key: {key.hex()}", flush=True)

        if args.mode in ("gcm", "etm"):
            return run_aead(args, input_data, key, output_path, aad)

        if args.mode == "ecb":
            if args.encrypt:
                result = encrypt_ecb(input_data, key)
            else:
                result = decrypt_ecb(input_data, key)

            write_binary_file(output_path, result)

            print(f"Готово: {output_path}")
            return 0

        if args.encrypt:
            iv = generate_random_bytes(16)

            encrypted_data = encrypt_data(
                input_data,
                key,
                args.mode,
                iv
            )

            result = iv + encrypted_data

        else:
            if args.iv:
                iv = parse_iv(args.iv)
                ciphertext = input_data
            else:
                if len(input_data) < 16:
                    raise ValueError(
                        "Входной файл должен содержать минимум 16 байт "
                        "для хранения IV."
                    )

                iv = input_data[:16]
                ciphertext = input_data[16:]

            result = decrypt_data(
                ciphertext,
                key,
                args.mode,
                iv
            )

        write_binary_file(output_path, result)

        print(f"Готово: {output_path}")
        return 0

    except AuthenticationError as error:
        print(f"[ERROR] Authentication failed: {error}", file=sys.stderr)
        return 1

    except (ValueError, OSError, CSPRNGError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
