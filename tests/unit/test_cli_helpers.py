import argparse
import io
from types import SimpleNamespace

import pytest

from cryptocore import cli_parser, derive_cli, dgst_cli
from cryptocore.cli_parser import (
    decrypt_data,
    encrypt_data,
    get_output_path,
    is_weak_key,
    parse_aad,
    parse_iv,
    parse_key,
    parse_nonce,
)


KEY = bytes(range(16))
IV = bytes(range(16, 32))
NONCE = bytes(range(12))

def test_parse_key():
    assert parse_key("000102030405060708090a0b0c0d0e0f") == KEY
    for bad in ("", "00", "zz" * 16, "00" * 15, "00" * 17):
        with pytest.raises(ValueError):
            parse_key(bad)


def test_parse_iv_and_nonce():
    assert parse_iv("00" * 16) == bytes(16)
    assert parse_nonce("00" * 12) == bytes(12)

    for bad in ("", "00", "zz" * 16, "00" * 15):
        with pytest.raises(ValueError):
            parse_iv(bad)

    for bad in ("", "00" * 11, "00" * 13, "zz" * 12):
        with pytest.raises(ValueError):
            parse_nonce(bad)


def test_parse_aad():
    assert parse_aad(None) == b""
    assert parse_aad("") == b""
    assert parse_aad("aabb") == b"\xaa\xbb"

    for bad in ("abc", "zz", "aabbc"):
        with pytest.raises(ValueError):
            parse_aad(bad)


def test_is_weak_key():
    assert is_weak_key(bytes(16))
    assert is_weak_key(b"\xff" * 16)
    assert is_weak_key(bytes(range(16)))
    assert is_weak_key(bytes(range(15, -1, -1)))
    assert not is_weak_key(bytes.fromhex("3a9f1c7e5b2d8046a1c3e9f07b5d2c84"))


def test_get_output_path():
    assert get_output_path("a.txt", False, "x.bin") == "x.bin"
    assert get_output_path("a.txt", False, None) == "a.txt.enc"
    assert get_output_path("a.txt", True, None) == "a.txt.dec"


@pytest.mark.parametrize("mode", ["cbc", "cfb", "ofb", "ctr"])
@pytest.mark.parametrize("size", [0, 1, 16, 17, 100])
def test_encrypt_decrypt_data_roundtrip(mode, size):
    data = bytes(range(size % 256)) * (size // 256 + 1)
    data = data[:size]
    assert decrypt_data(encrypt_data(data, KEY, mode, IV), KEY, mode, IV) == data


def test_encrypt_data_unknown_mode():
    with pytest.raises(ValueError):
        encrypt_data(b"x", KEY, "xts", IV)
    with pytest.raises(ValueError):
        decrypt_data(b"x", KEY, "xts", IV)


def test_build_parsers():
    assert isinstance(cli_parser.build_parser(), argparse.ArgumentParser)
    assert isinstance(dgst_cli.build_dgst_parser(), argparse.ArgumentParser)
    assert isinstance(derive_cli.build_derive_parser(), argparse.ArgumentParser)

def test_parse_mac_key():
    assert dgst_cli.parse_mac_key(" 0a0b ") == b"\x0a\x0b"
    assert dgst_cli.parse_mac_key("00" * 16, exact_length=16) == bytes(16)

    for bad, kwargs in (
        ("", {}),
        ("abc", {}),
        ("zz", {}),
        ("00" * 8, {"exact_length": 16}),
    ):
        with pytest.raises(ValueError):
            dgst_cli.parse_mac_key(bad, **kwargs)


def test_format_line_matches_sha256sum_style():
    assert dgst_cli.format_line("ab" * 32, "f.txt") == "ab" * 32 + "  f.txt"


def test_compute_digest_hmac_cmac_on_file(tmp_path):
    import hashlib
    import hmac as std_hmac

    path = tmp_path / "f.bin"
    path.write_bytes(b"hello world" * 1000)
    data = path.read_bytes()

    assert dgst_cli.compute_digest("sha256", str(path)) == hashlib.sha256(data).hexdigest()
    assert dgst_cli.compute_hmac("sha256", b"k" * 8, str(path)) == (
        std_hmac.new(b"k" * 8, data, hashlib.sha256).hexdigest()
    )
    assert len(dgst_cli.compute_cmac(bytes(16), str(path))) == 32

    with pytest.raises(OSError):
        dgst_cli.compute_digest("sha256", str(tmp_path / "none"))
    with pytest.raises(ValueError):
        dgst_cli.compute_digest("md5", str(path))


def test_read_expected_mac(tmp_path):
    path = tmp_path / "m.txt"
    value = "ab" * 32

    path.write_text(f"{value.upper()}  file.txt\n")
    assert dgst_cli.read_expected_mac(str(path), 32, "HMAC") == value

    path.write_bytes(b"\xef\xbb\xbf" + value.encode() + b"\r\n")
    assert dgst_cli.read_expected_mac(str(path), 32, "HMAC") == value

    path.write_bytes(b"\xff\xfe" + value.encode("utf-16-le"))
    assert dgst_cli.read_expected_mac(str(path), 32, "HMAC") == value

    for content in ("", "\n\n", "zz" * 32, "ab" * 31):
        path.write_text(content)
        with pytest.raises(ValueError):
            dgst_cli.read_expected_mac(str(path), 32, "HMAC")

    with pytest.raises(OSError):
        dgst_cli.read_expected_mac(str(tmp_path / "none"), 32, "HMAC")


def test_parse_salt_argument():
    assert derive_cli.parse_salt_argument("0aff") == (b"\x0a\xff", False)
    assert derive_cli.parse_salt_argument("salty") == (b"salty", True)
    assert derive_cli.parse_salt_argument("abc") == (b"abc", True)

    with pytest.raises(ValueError):
        derive_cli.parse_salt_argument("")


def test_generate_salt_is_random_16_bytes():
    first = derive_cli.generate_salt()
    second = derive_cli.generate_salt()
    assert len(first) == derive_cli.SALT_SIZE == 16
    assert first != second


def test_read_password_sources(tmp_path, monkeypatch):
    def ns(**kwargs):
        values = {
            "password": None,
            "password_file": None,
            "password_env": None,
        }
        values.update(kwargs)
        return argparse.Namespace(**values)

    assert derive_cli.read_password(ns(password="пароль")) == bytearray("пароль".encode())

    monkeypatch.setenv("CC_TEST_PW", "from-env")
    assert derive_cli.read_password(ns(password_env="CC_TEST_PW")) == bytearray(b"from-env")

    with pytest.raises(ValueError):
        derive_cli.read_password(ns(password_env="CC_TEST_MISSING_VAR"))

    path = tmp_path / "pw.txt"
    path.write_bytes(b"secret\n")
    assert derive_cli.read_password(ns(password_file=str(path))) == bytearray(b"secret")

    path.write_bytes(b"secret\r\n")
    assert derive_cli.read_password(ns(password_file=str(path))) == bytearray(b"secret")

    path.write_bytes(b"secret\n\n")
    assert derive_cli.read_password(ns(password_file=str(path))) == bytearray(b"secret\n")

    with pytest.raises(OSError):
        derive_cli.read_password(ns(password_file=str(tmp_path / "none")))

    class FakeStdin:
        buffer = io.BytesIO(b"stdin-pass\n")

    monkeypatch.setattr(derive_cli.sys, "stdin", FakeStdin())
    assert derive_cli.read_password(ns(password_file="-")) == bytearray(b"stdin-pass")

def _prepare_cli(monkeypatch, tmp_path, args, data=b"input-data"):
    """Создаёт входной файл и подготавливает sys.argv для main()."""
    input_path = tmp_path / "input.bin"
    input_path.write_bytes(data)
    monkeypatch.setattr(
        cli_parser.sys,
        "argv",
        ["cryptocore", *args, "--input", str(input_path)],
    )
    return input_path


def _base_args(mode="cbc", operation="--encrypt", extra=None):
    args = [
        "--algorithm", "aes",
        "--mode", mode,
        operation,
    ]
    if extra:
        args.extend(extra)
    return args


def test_main_dispatches_dgst_and_derive(monkeypatch):
    calls = []

    monkeypatch.setattr(cli_parser, "run_dgst", lambda args: calls.append(("dgst", args)) or 7)
    monkeypatch.setattr(cli_parser, "run_derive", lambda args: calls.append(("derive", args)) or 8)

    monkeypatch.setattr(cli_parser.sys, "argv", ["cryptocore", "dgst", "--help"])
    assert cli_parser.main() == 7

    monkeypatch.setattr(cli_parser.sys, "argv", ["cryptocore", "derive", "--help"])
    assert cli_parser.main() == 8

    assert calls == [
        ("dgst", ["--help"]),
        ("derive", ["--help"]),
    ]


def test_main_requires_key_for_decryption(monkeypatch, tmp_path, capsys):
    _prepare_cli(
        monkeypatch,
        tmp_path,
        _base_args("cbc", "--decrypt"),
    )

    assert cli_parser.main() == 1
    assert "параметр --key обязателен" in capsys.readouterr().err


@pytest.mark.parametrize(
    "mode, extra, expected",
    [
        ("cbc", ["--iv", "00" * 16], "--iv нельзя указывать"),
        ("etm", ["--iv", "00" * 12], "--iv нельзя указывать"),
        ("cbc", ["--aad", "aabb"], "--aad поддерживается только"),
    ],
)
def test_main_rejects_mode_specific_arguments(
    monkeypatch, tmp_path, capsys, mode, extra, expected
):
    _prepare_cli(
        monkeypatch,
        tmp_path,
        _base_args(mode, "--encrypt", extra + ["--key", KEY.hex()]),
    )

    assert cli_parser.main() == 1
    assert expected in capsys.readouterr().err


def test_main_rejects_invalid_aad(monkeypatch, tmp_path, capsys):
    _prepare_cli(
        monkeypatch,
        tmp_path,
        _base_args("gcm", "--encrypt", ["--aad", "abc", "--key", KEY.hex()]),
    )

    assert cli_parser.main() == 1
    assert "AAD" in capsys.readouterr().err


def test_main_reads_input_file_error(monkeypatch, tmp_path, capsys):
    input_path = _prepare_cli(
        monkeypatch,
        tmp_path,
        _base_args("cbc", "--encrypt", ["--key", KEY.hex()]),
    )

    input_path.unlink()

    assert cli_parser.main() == 1
    assert "Ошибка" in capsys.readouterr().err


def test_main_invalid_key_is_reported(monkeypatch, tmp_path, capsys):
    _prepare_cli(
        monkeypatch,
        tmp_path,
        _base_args("cbc", "--encrypt", ["--key", "bad"]),
    )

    assert cli_parser.main() == 1
    assert "Ключ AES-128" in capsys.readouterr().err


def test_main_uses_generated_key_and_encrypts_non_aead(
    monkeypatch, tmp_path, capsys
):
    _prepare_cli(monkeypatch, tmp_path, _base_args("cbc", "--encrypt"))

    written = {}
    monkeypatch.setattr(cli_parser, "generate_key", lambda: KEY)
    monkeypatch.setattr(cli_parser, "generate_random_bytes", lambda size: IV)
    monkeypatch.setattr(
        cli_parser,
        "encrypt_data",
        lambda data, key, mode, iv: b"ciphertext",
    )
    monkeypatch.setattr(
        cli_parser,
        "write_binary_file",
        lambda path, data: written.update(path=path, data=data),
    )

    assert cli_parser.main() == 0
    assert written["data"] == IV + b"ciphertext"
    output = capsys.readouterr().out
    assert KEY.hex() in output
    assert "Готово:" in output


def test_main_warns_for_explicit_weak_key(monkeypatch, tmp_path, capsys):
    _prepare_cli(
        monkeypatch,
        tmp_path,
        _base_args("ecb", "--encrypt", ["--key", bytes(16).hex()]),
    )
    monkeypatch.setattr(cli_parser, "encrypt_ecb", lambda data, key: b"encrypted")
    monkeypatch.setattr(cli_parser, "write_binary_file", lambda path, data: None)

    assert cli_parser.main() == 0
    err = capsys.readouterr().err
    assert "передача ключа через командную строку" in err
    assert "выглядит слабым" in err


@pytest.mark.parametrize("operation", ["--encrypt", "--decrypt"])
def test_main_ecb_encrypt_and_decrypt(
    monkeypatch, tmp_path, operation, capsys
):
    _prepare_cli(
        monkeypatch,
        tmp_path,
        _base_args("ecb", operation, ["--key", KEY.hex()]),
    )

    written = {}
    monkeypatch.setattr(cli_parser, "encrypt_ecb", lambda data, key: b"ecb-encrypted")
    monkeypatch.setattr(cli_parser, "decrypt_ecb", lambda data, key: b"ecb-decrypted")
    monkeypatch.setattr(
        cli_parser,
        "write_binary_file",
        lambda path, data: written.update(data=data),
    )

    assert cli_parser.main() == 0
    expected = b"ecb-encrypted" if operation == "--encrypt" else b"ecb-decrypted"
    assert written["data"] == expected
    assert "Готово:" in capsys.readouterr().out


def test_main_decrypts_with_iv_stored_in_file(monkeypatch, tmp_path):
    _prepare_cli(
        monkeypatch,
        tmp_path,
        _base_args("cbc", "--decrypt", ["--key", KEY.hex()]),
        data=IV + b"ciphertext",
    )

    calls = {}
    monkeypatch.setattr(
        cli_parser,
        "decrypt_data",
        lambda data, key, mode, iv: calls.update(data=data, iv=iv, mode=mode) or b"plain",
    )
    monkeypatch.setattr(cli_parser, "write_binary_file", lambda path, data: None)

    assert cli_parser.main() == 0
    assert calls == {"data": b"ciphertext", "iv": IV, "mode": "cbc"}


def test_main_decrypts_with_explicit_iv(monkeypatch, tmp_path):
    _prepare_cli(
        monkeypatch,
        tmp_path,
        _base_args("cbc", "--decrypt", ["--key", KEY.hex(), "--iv", IV.hex()]),
        data=b"ciphertext",
    )

    calls = {}
    monkeypatch.setattr(
        cli_parser,
        "decrypt_data",
        lambda data, key, mode, iv: calls.update(data=data, iv=iv) or b"plain",
    )
    monkeypatch.setattr(cli_parser, "write_binary_file", lambda path, data: None)

    assert cli_parser.main() == 0
    assert calls == {"data": b"ciphertext", "iv": IV}


def test_main_rejects_short_file_without_embedded_iv(
    monkeypatch, tmp_path, capsys
):
    _prepare_cli(
        monkeypatch,
        tmp_path,
        _base_args("cbc", "--decrypt", ["--key", KEY.hex()]),
        data=b"short",
    )

    assert cli_parser.main() == 1
    assert "минимум 16 байт" in capsys.readouterr().err


def test_main_dispatches_aead(monkeypatch, tmp_path):
    _prepare_cli(
        monkeypatch,
        tmp_path,
        _base_args("gcm", "--encrypt", ["--key", KEY.hex(), "--aad", "aabb"]),
    )

    calls = {}
    monkeypatch.setattr(
        cli_parser,
        "run_aead",
        lambda args, data, key, output, aad: calls.update(
            mode=args.mode, data=data, key=key, output=output, aad=aad
        ) or 0,
    )

    assert cli_parser.main() == 0
    assert calls["mode"] == "gcm"
    assert calls["key"] == KEY
    assert calls["aad"] == b"\xaa\xbb"

def test_run_aead_gcm_encrypt_with_explicit_nonce(monkeypatch, capsys):
    calls = {}

    class FakeGCM:
        def __init__(self, key, nonce):
            calls["key"] = key
            calls["nonce"] = nonce

        def encrypt(self, data, aad):
            calls["encrypt"] = (data, aad)
            return b"gcm-result"

    monkeypatch.setattr(cli_parser, "GCM", FakeGCM)
    monkeypatch.setattr(
        cli_parser,
        "write_binary_file_atomic",
        lambda path, data: calls.update(path=path, result=data),
    )

    args = SimpleNamespace(encrypt=True, mode="gcm", iv=NONCE.hex())
    assert cli_parser.run_aead(args, b"plain", KEY, "out.bin", b"aad") == 0

    assert calls["key"] == KEY
    assert calls["nonce"] == NONCE
    assert calls["encrypt"] == (b"plain", b"aad")
    assert calls["result"] == b"gcm-result"
    assert "nonce задан вручную" in capsys.readouterr().err


def test_run_aead_gcm_encrypt_with_generated_nonce(monkeypatch):
    calls = []

    class FakeGCM:
        def __init__(self, key, nonce):
            calls.append((key, nonce))

        def encrypt(self, data, aad):
            return b"encrypted"

    monkeypatch.setattr(cli_parser, "GCM", FakeGCM)
    monkeypatch.setattr(cli_parser, "write_binary_file_atomic", lambda path, data: None)

    args = SimpleNamespace(encrypt=True, mode="gcm", iv=None)
    assert cli_parser.run_aead(args, b"plain", KEY, "out.bin", b"") == 0
    assert calls == [(KEY, None)]


def test_run_aead_etm_encrypt(monkeypatch):
    calls = []

    class FakeETM:
        def __init__(self, key):
            calls.append(("init", key))

        def encrypt(self, data, aad):
            calls.append(("encrypt", data, aad))
            return b"etm-result"

    monkeypatch.setattr(cli_parser, "EncryptThenMAC", FakeETM)
    monkeypatch.setattr(
        cli_parser,
        "write_binary_file_atomic",
        lambda path, data: calls.append(("write", path, data)),
    )

    args = SimpleNamespace(encrypt=True, mode="etm", iv=None)
    assert cli_parser.run_aead(args, b"plain", KEY, "out.bin", b"aad") == 0
    assert ("encrypt", b"plain", b"aad") in calls
    assert ("write", "out.bin", b"etm-result") in calls


@pytest.mark.parametrize(
    "mode, iv, expected_input",
    [
        ("gcm", NONCE.hex(), NONCE + b"ciphertext"),
        ("gcm", None, b"ciphertext"),
        ("etm", None, b"ciphertext"),
    ],
)
def test_run_aead_decrypt_paths(monkeypatch, mode, iv, expected_input):
    calls = {}

    class FakeGCM:
        def __init__(self, key, nonce=None):
            calls["gcm_init"] = (key, nonce)

        def decrypt(self, data, aad):
            calls["gcm_decrypt"] = (data, aad)
            return b"plain"

    class FakeETM:
        def __init__(self, key):
            calls["etm_init"] = key

        def decrypt(self, data, aad):
            calls["etm_decrypt"] = (data, aad)
            return b"plain"

    monkeypatch.setattr(cli_parser, "GCM", FakeGCM)
    monkeypatch.setattr(cli_parser, "EncryptThenMAC", FakeETM)
    monkeypatch.setattr(cli_parser, "write_binary_file_atomic", lambda path, data: None)

    args = SimpleNamespace(encrypt=False, mode=mode, iv=iv)
    assert cli_parser.run_aead(args, b"ciphertext", KEY, "out.bin", b"aad") == 0

    if mode == "gcm":
        assert calls["gcm_decrypt"] == (expected_input, b"aad")
    else:
        assert calls["etm_decrypt"] == (expected_input, b"aad")

def test_main_handles_authentication_error(monkeypatch, tmp_path, capsys):
    from cryptocore.aead import AuthenticationError

    _prepare_cli(
        monkeypatch,
        tmp_path,
        _base_args("gcm", "--decrypt", ["--key", KEY.hex()]),
    )
    monkeypatch.setattr(
        cli_parser,
        "run_aead",
        lambda *args: (_ for _ in ()).throw(AuthenticationError("bad tag")),
    )

    assert cli_parser.main() == 1
    assert "Authentication failed" in capsys.readouterr().err


def test_main_handles_csprng_error(monkeypatch, tmp_path, capsys):
    from cryptocore.csprng import CSPRNGError

    _prepare_cli(monkeypatch, tmp_path, _base_args("cbc", "--encrypt"))
    monkeypatch.setattr(
        cli_parser,
        "generate_key",
        lambda: (_ for _ in ()).throw(CSPRNGError("rng failed")),
    )

    assert cli_parser.main() == 1
    assert "rng failed" in capsys.readouterr().err


def test_main_handles_output_oserror(monkeypatch, tmp_path, capsys):
    _prepare_cli(
        monkeypatch,
        tmp_path,
        _base_args("ecb", "--encrypt", ["--key", KEY.hex()]),
    )
    monkeypatch.setattr(cli_parser, "encrypt_ecb", lambda data, key: b"encrypted")
    monkeypatch.setattr(
        cli_parser,
        "write_binary_file",
        lambda path, data: (_ for _ in ()).throw(OSError("disk error")),
    )

    assert cli_parser.main() == 1
    assert "disk error" in capsys.readouterr().err


def test_parse_key_rejects_wrong_decoded_length():
    with pytest.raises(ValueError, match="размер 16 байт"):
        cli_parser.parse_key("00 " + "00" * 14 + " ")


def test_parse_iv_rejects_wrong_decoded_length():
    with pytest.raises(ValueError, match="размер 16 байт"):
        cli_parser.parse_iv("00 " + "00" * 14 + " ")


def test_main_warns_for_descending_weak_key(monkeypatch, tmp_path, capsys):
    _prepare_cli(
        monkeypatch,
        tmp_path,
        _base_args("cbc", "--encrypt", ["--key", "0f0e0d0c0b0a09080706050403020100"]),
    )

    assert cli_parser.main() == 0
    assert "выглядит слабым" in capsys.readouterr().err


def test_main_aead_with_non_weak_explicit_key(monkeypatch, tmp_path, capsys):
    normal_key = "9f2c71a4d83b650e12c7a9365b40e8d1"

    _prepare_cli(
        monkeypatch,
        tmp_path,
        _base_args("gcm", "--encrypt", ["--key", normal_key]),
    )

    monkeypatch.setattr(cli_parser, "run_aead", lambda *args: 0)

    assert cli_parser.main() == 0
    assert "выглядит слабым" not in capsys.readouterr().err


def test_main_etm_rejects_iv_during_decryption(monkeypatch, tmp_path, capsys):
    _prepare_cli(
        monkeypatch,
        tmp_path,
        _base_args(
            "etm",
            "--decrypt",
            ["--key", "9f2c71a4d83b650e12c7a9365b40e8d1", "--iv", "00" * 16],
        ),
    )

    assert cli_parser.main() == 1
    assert "--iv/--nonce не поддерживается" in capsys.readouterr().err

def test_cli_parser_runs_main_when_executed(tmp_path):
    import os
    import subprocess
    import sys
    from pathlib import Path

    input_file = tmp_path / "input.bin"
    output_file = tmp_path / "output.bin"
    input_file.write_bytes(b"test data")

    env = os.environ.copy()
    src_path = str(Path(__file__).resolve().parents[2] / "src")
    env["PYTHONPATH"] = src_path + os.pathsep + env.get("PYTHONPATH", "")

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "cryptocore.cli_parser",
            "--algorithm", "aes",
            "--mode", "ecb",
            "--encrypt",
            "--key", "9f2c71a4d83b650e12c7a9365b40e8d1",
            "--input", str(input_file),
            "--output", str(output_file),
        ],
        capture_output=True,
        text=True,
        env=env,
        cwd=tmp_path,
    )

    assert result.returncode == 0, result.stderr
    assert output_file.exists()

def test_cli_parser_main_guard(monkeypatch):
    import runpy
    import sys

    monkeypatch.setattr(
        sys,
        "argv",
        ["cli_parser.py", "--help"],
    )

    with pytest.raises(SystemExit) as exc:
        runpy.run_module(
            "cryptocore.cli_parser",
            run_name="__main__",
        )

    assert exc.value.code == 0