import contextlib
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

from cryptocore import derive_cli

SRC = str(Path(__file__).resolve().parents[1] / "src")

LINE = re.compile(r"^([0-9a-f]+) ([0-9a-f]+)$")


def run_derive(*arguments, env_extra=None, stdin_data=None):
    existing = os.environ.get("PYTHONPATH")
    env = {
        **os.environ,
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONPATH": SRC + (os.pathsep + existing if existing else ""),
        **(env_extra or {}),
    }

    return subprocess.run(
        [sys.executable, "-m", "cryptocore.cli_parser", "derive", *arguments],
        input=stdin_data,
        capture_output=True,
        env=env,
    )


def out(result):
    return result.stdout.decode("utf-8").replace("\r\n", "\n")


def err(result):
    return result.stderr.decode("utf-8").replace("\r\n", "\n")


def parse_line(result):
    match = LINE.match(out(result).strip())
    assert match, out(result)
    return match.group(1), match.group(2)


def expected(password, salt, iterations, length):
    return hashlib.pbkdf2_hmac("sha256", password, salt, iterations, length).hex()

def test_output_format_key_space_salt():
    result = run_derive("--password", "password", "--salt", "73616c74",
                        "--iterations", "1", "--length", "20")

    assert result.returncode == 0
    assert out(result) == "120fb6cffcf8b32c43e7225256c4f837a86548c9 73616c74\n"


def test_rfc_6070_inputs_second_vector_via_cli():
    result = run_derive("--password", "password", "--salt", "73616c74",
                        "--iterations", "2", "--length", "20")

    assert out(result).split()[0] == "ae4d0c95af6b46d32d0adff928f06dd02a303f8e"


def test_defaults_are_100000_iterations_and_32_bytes():
    args = derive_cli.build_derive_parser().parse_args(["--password", "x"])

    assert args.iterations == 100_000
    assert args.length == 32
    assert args.algorithm == "pbkdf2"
    assert args.salt is None and args.output is None


def test_default_length_is_32_bytes_when_not_given():
    result = run_derive("--password", "x", "--iterations", "2")
    key, salt = parse_line(result)

    assert len(key) == 64 and len(salt) == 32


def test_same_parameters_same_output():
    args = ("--password", "pw", "--salt", "00112233445566778899aabbccddeeff",
            "--iterations", "50", "--length", "40")

    assert out(run_derive(*args)) == out(run_derive(*args))


def test_matches_hashlib_for_special_characters():
    password = "p@ss w0rd!$&'\"\\ ключ"
    result = run_derive("--password", password, "--salt", "a1b2c3d4e5f60123",
                        "--iterations", "30", "--length", "24")

    assert result.returncode == 0
    assert parse_line(result)[0] == expected(password.encode("utf-8"),
                                             bytes.fromhex("a1b2c3d4e5f60123"), 30, 24)


@pytest.mark.parametrize("length", [1, 16, 32, 33, 64, 100])
def test_exact_key_length(length):
    result = run_derive("--password", "x", "--salt", "00" * 16,
                        "--iterations", "2", "--length", str(length))

    assert len(parse_line(result)[0]) == length * 2

def test_random_salt_is_16_bytes_and_differs_between_runs():
    salts = set()

    for _ in range(4):
        result = run_derive("--password", "x", "--iterations", "2")
        key, salt = parse_line(result)
        assert len(salt) == 32
        assert key == expected(b"x", bytes.fromhex(salt), 2, 32)
        salts.add(salt)

    assert len(salts) == 4


def test_1000_generated_salts_are_unique():
    salts = {derive_cli.generate_salt() for _ in range(1000)}

    assert len(salts) == 1000
    assert all(len(salt) == 16 for salt in salts)


def test_generated_salt_is_not_degenerate():
    ones = sum(bin(int.from_bytes(derive_cli.generate_salt(), "big")).count("1")
               for _ in range(500))

    assert 0.45 < ones / (500 * 128) < 0.55


def test_text_salt_is_used_as_utf8_with_warning():
    result = run_derive("--password", "app_key", "--salt", "fixedappsalt",
                        "--iterations", "10", "--length", "32")
    key, salt = parse_line(result)

    assert result.returncode == 0
    assert salt == b"fixedappsalt".hex()
    assert key == expected(b"app_key", b"fixedappsalt", 10, 32)
    assert "не является HEX" in err(result)


def test_hex_salt_may_be_uppercase():
    lower = run_derive("--password", "x", "--salt", "abcdef01", "--iterations", "2")
    upper = run_derive("--password", "x", "--salt", "ABCDEF01", "--iterations", "2")

    assert out(lower) == out(upper)


def test_empty_salt_is_rejected():
    result = run_derive("--password", "x", "--salt", "")

    assert result.returncode == 1
    assert "Соль" in err(result)


def test_short_salt_and_few_iterations_warn_but_work():
    result = run_derive("--password", "password", "--salt", "73616c74", "--iterations", "1")

    assert result.returncode == 0
    assert "короткая соль" in err(result)
    assert "малое число итераций" in err(result)

def test_output_file_contains_raw_key_without_salt(tmp_path: Path):
    target = tmp_path / "key.bin"
    result = run_derive("--password", "app_key", "--salt", "00112233445566778899aabbccddeeff",
                        "--iterations", "20", "--length", "32", "--output", str(target))
    raw = target.read_bytes()

    assert result.returncode == 0
    assert len(raw) == 32
    assert raw == hashlib.pbkdf2_hmac("sha256", b"app_key", bytes.fromhex("00112233445566778899aabbccddeeff"), 20, 32)
    assert bytes.fromhex("00112233445566778899aabbccddeeff") not in raw


def test_output_mode_does_not_print_key(tmp_path: Path):
    target = tmp_path / "key.bin"
    result = run_derive("--password", "pw", "--salt", "00" * 16, "--iterations", "5",
                        "--output", str(target))

    assert target.read_bytes().hex() not in out(result)
    assert "00" * 16 in out(result)


def test_output_with_random_salt_prints_salt_that_reproduces_key(tmp_path: Path):
    target = tmp_path / "key.bin"
    result = run_derive("--password", "pw", "--iterations", "5", "--output", str(target))
    salt = re.search(r"salt: ([0-9a-f]+)", out(result)).group(1)

    assert target.read_bytes().hex() == expected(b"pw", bytes.fromhex(salt), 5, 32)


@pytest.mark.skipif(os.name == "nt", reason="права доступа POSIX")
def test_output_file_is_private(tmp_path: Path):
    target = tmp_path / "key.bin"
    run_derive("--password", "pw", "--salt", "00" * 16, "--iterations", "2", "--output", str(target))

    assert (target.stat().st_mode & 0o077) == 0


def test_output_failure_is_error(tmp_path: Path):
    result = run_derive("--password", "pw", "--salt", "00" * 16, "--iterations", "2",
                        "--output", str(tmp_path / "no_such_dir" / "key.bin"))

    assert result.returncode == 1

def test_password_from_environment_variable():
    result = run_derive("--password-env", "MY_KDF_PASSWORD", "--salt", "00" * 16,
                        "--iterations", "7", env_extra={"MY_KDF_PASSWORD": "from env"})

    assert parse_line(result)[0] == expected(b"from env", bytes(16), 7, 32)


def test_password_from_file_strips_one_trailing_newline(tmp_path: Path):
    for name, content in (("a", b"secret"), ("b", b"secret\n"), ("c", b"secret\r\n")):
        (tmp_path / name).write_bytes(content)

    keys = {
        parse_line(run_derive("--password-file", str(tmp_path / name),
                              "--salt", "00" * 16, "--iterations", "3"))[0]
        for name in "abc"
    }

    assert keys == {expected(b"secret", bytes(16), 3, 32)}


def test_only_one_trailing_newline_is_removed(tmp_path: Path):
    path = tmp_path / "pw"
    path.write_bytes(b"secret\n\n")

    result = run_derive("--password-file", str(path), "--salt", "00" * 16, "--iterations", "3")

    assert parse_line(result)[0] == expected(b"secret\n", bytes(16), 3, 32)


def test_password_from_stdin():
    result = run_derive("--password-file", "-", "--salt", "00" * 16, "--iterations", "3",
                        stdin_data=b"piped\n")

    assert parse_line(result)[0] == expected(b"piped", bytes(16), 3, 32)


def test_binary_password_file(tmp_path: Path):
    raw = bytes(range(1, 40)) + b"\xff\xfe"
    path = tmp_path / "pw.bin"
    path.write_bytes(raw)

    result = run_derive("--password-file", str(path), "--salt", "00" * 16, "--iterations", "3")

    assert parse_line(result)[0] == expected(raw, bytes(16), 3, 32)


def test_three_password_sources_agree(tmp_path: Path):
    path = tmp_path / "pw"
    path.write_bytes(b"same\n")
    common = ("--salt", "00" * 16, "--iterations", "4")

    a = out(run_derive("--password", "same", *common))
    b = out(run_derive("--password-file", str(path), *common))
    c = out(run_derive("--password-env", "PW_X", *common, env_extra={"PW_X": "same"}))

    assert a == b == c


def test_password_sources_are_mutually_exclusive():
    result = run_derive("--password", "a", "--password-env", "X")

    assert result.returncode == 2
    assert "not allowed with" in err(result)


def test_password_is_required():
    result = run_derive("--salt", "00")

    assert result.returncode == 2


def test_missing_env_and_file_are_errors(tmp_path: Path):
    result = run_derive("--password-env", "SURELY_NOT_SET_12345")
    assert result.returncode == 1 and "не задана" in err(result)

    result = run_derive("--password-file", str(tmp_path / "nope"))
    assert result.returncode == 1 and "не найден" in err(result)

@pytest.mark.parametrize("bad", [["--iterations", "0"], ["--iterations", "-5"],
                                 ["--length", "0"], ["--length", "-1"]])
def test_non_positive_numbers_rejected(bad):
    result = run_derive("--password", "x", *bad)

    assert result.returncode == 1
    assert out(result) == ""


@pytest.mark.parametrize("bad", [["--iterations", "abc"], ["--length", "1.5"],
                                 ["--algorithm", "scrypt"]])
def test_invalid_values_rejected_by_parser(bad):
    result = run_derive("--password", "x", *bad)

    assert result.returncode == 2


def test_algorithm_pbkdf2_accepted_explicitly():
    result = run_derive("--password", "x", "--algorithm", "pbkdf2", "--iterations", "2")

    assert result.returncode == 0

def test_cli_output_matches_openssl_kdf():
    openssl = shutil.which("openssl")

    if openssl is None:
        pytest.skip("OpenSSL не установлен или не найден в PATH.")

    reference = subprocess.run(
        [openssl, "kdf", "-keylen", "32", "-kdfopt", "digest:SHA256",
         "-kdfopt", "pass:test", "-kdfopt", "hexsalt:1234567890abcdef",
         "-kdfopt", "iter:1000", "PBKDF2"],
        capture_output=True, text=True,
    )

    if reference.returncode != 0:
        pytest.skip("'openssl kdf' недоступен в этой версии OpenSSL.")

    result = run_derive("--password", "test", "--salt", "1234567890abcdef",
                        "--iterations", "1000", "--length", "32")

    assert parse_line(result)[0] == reference.stdout.strip().replace(":", "").lower()

def test_read_password_returns_mutable_buffer():
    args = derive_cli.build_derive_parser().parse_args(["--password", "secret"])
    buffer = derive_cli.read_password(args)

    assert isinstance(buffer, bytearray) and bytes(buffer) == b"secret"


def test_wipe_zeroes_buffer():
    buffer = bytearray(b"secret")
    derive_cli._wipe(buffer)

    assert bytes(buffer) == bytes(6)


def test_password_buffer_is_zeroed_after_derivation():
    captured = {}

    def spy(password, salt, iterations, length):
        captured["buffer"] = password
        captured["copy"] = bytes(password)
        return bytes(length)

    with mock.patch.object(derive_cli, "pbkdf2_hmac_sha256", spy), \
            contextlib.redirect_stdout(io.StringIO()):
        code = derive_cli.run_derive(["--password", "secret", "--salt", "00" * 16,
                                      "--iterations", "20000"])

    assert code == 0
    assert captured["copy"] == b"secret"
    assert bytes(captured["buffer"]) == bytes(6)


def test_password_buffer_is_zeroed_even_on_error():
    captured = {}

    def failing(password, salt, iterations, length):
        captured["buffer"] = password
        raise ValueError("boom")

    with mock.patch.object(derive_cli, "pbkdf2_hmac_sha256", failing), \
            contextlib.redirect_stderr(io.StringIO()):
        code = derive_cli.run_derive(["--password", "secret", "--salt", "00" * 16,
                                      "--iterations", "20000"])

    assert code == 1
    assert bytes(captured["buffer"]) == bytes(6)

def test_other_commands_still_work(tmp_path: Path):
    existing = os.environ.get("PYTHONPATH")
    env = {**os.environ, "PYTHONUTF8": "1",
           "PYTHONPATH": SRC + (os.pathsep + existing if existing else "")}
    data = tmp_path / "f.txt"
    data.write_bytes(b"abc")

    dgst = subprocess.run([sys.executable, "-m", "cryptocore.cli_parser", "dgst",
                           "--algorithm", "sha256", "--input", str(data)],
                          capture_output=True, text=True, env=env)
    assert dgst.stdout.startswith("ba7816bf8f01cfea414140de5dae2223")

    enc = subprocess.run([sys.executable, "-m", "cryptocore.cli_parser", "--algorithm", "aes",
                          "--mode", "gcm", "--encrypt", "--key", "00112233445566778899aabbccddeeff",
                          "--input", str(data), "--output", str(tmp_path / "o.bin")],
                         capture_output=True, text=True, env=env)
    assert enc.returncode == 0
