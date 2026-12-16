import builtins
import hashlib
import hmac
import io
from pathlib import Path
from types import SimpleNamespace

import pytest

import cryptocore.dgst_cli as dgst_cli

def test_parse_mac_key_valid():
    assert dgst_cli.parse_mac_key("aabbcc") == bytes.fromhex("aabbcc")


@pytest.mark.parametrize(
    "value",
    ["", "abc", "zzzz"],
)


def test_parse_mac_key_invalid(value):
    with pytest.raises(ValueError):
        dgst_cli.parse_mac_key(value)


def test_parse_mac_key_wrong_exact_length():
    with pytest.raises(ValueError):
        dgst_cli.parse_mac_key("aabb", exact_length=16)


def test_parse_mac_key_exact_length():
    key = "11" * 16
    assert dgst_cli.parse_mac_key(key, exact_length=16) == bytes.fromhex(key)


def test_open_input_stdin():
    assert dgst_cli._open_input("-") is None


def test_open_input_directory(tmp_path):
    with pytest.raises(OSError, match="каталог"):
        dgst_cli._open_input(str(tmp_path))


def test_open_input_missing_file(tmp_path):
    with pytest.raises(OSError, match="не найден"):
        dgst_cli._open_input(str(tmp_path / "missing.txt"))


@pytest.mark.parametrize(
    "error",
    [PermissionError("denied"), OSError("read error")],
)
def test_open_input_os_errors(monkeypatch, error):
    monkeypatch.setattr(dgst_cli.os.path, "isdir", lambda path: False)

    def fake_open(*args, **kwargs):
        raise error

    monkeypatch.setattr(builtins, "open", fake_open)

    with pytest.raises(OSError):
        dgst_cli._open_input("file.txt")


def test_feed_stream_stdin(monkeypatch):
    monkeypatch.setattr(
        dgst_cli.sys,
        "stdin",
        SimpleNamespace(buffer=io.BytesIO(b"abc")),
    )

    received = []
    dgst_cli._feed_stream(received.append, "-")

    assert received == [b"abc"]


def test_feed_stream_file(tmp_path):
    path = tmp_path / "data.bin"
    path.write_bytes(b"abc")

    received = []
    dgst_cli._feed_stream(received.append, str(path))

    assert received == [b"abc"]


def test_feed_stream_stdin_read_error(monkeypatch):
    class BrokenStream:
        def read(self, size):
            raise OSError("read error")

    monkeypatch.setattr(
        dgst_cli.sys,
        "stdin",
        SimpleNamespace(buffer=BrokenStream()),
    )

    with pytest.raises(OSError, match="Не удалось прочитать"):
        dgst_cli._feed_stream(lambda chunk: None, "-")


def test_compute_digest():

    assert hashlib.sha256(b"abc").hexdigest() == (
        "ba7816bf8f01cfea414140de5dae2223"
        "b00361a396177a9cb410ff61f20015ad"
    )


def test_compute_hmac(tmp_path):
    path = tmp_path / "data.txt"
    path.write_bytes(b"abc")
    key = b"secret"

    result = dgst_cli.compute_hmac("sha256", key, str(path))
    expected = hmac.new(key, b"abc", hashlib.sha256).hexdigest()

    assert result == expected


def test_compute_cmac(tmp_path):
    path = tmp_path / "data.txt"
    message = bytes.fromhex("6bc1bee22e409f96e93d7e117393172a")
    key = bytes.fromhex("2b7e151628aed2a6abf7158809cf4f3c")
    path.write_bytes(message)

    result = dgst_cli.compute_cmac(key, str(path))

    assert result == "070a16b46b4d4144f79bdd9dd04a287c"


def test_format_line():
    assert dgst_cli.format_line("abcd", "file.txt") == "abcd  file.txt"


def test_decode_text_utf8():
    assert dgst_cli._decode_text(b"hello") == "hello"


def test_decode_text_utf8_bom():
    assert dgst_cli._decode_text(b"\xef\xbb\xbfhello") == "hello"


def test_decode_text_utf16():
    raw = "hello".encode("utf-16")
    assert dgst_cli._decode_text(raw) == "hello"


def test_decode_text_invalid_utf8():
    assert "\ufffd" in dgst_cli._decode_text(b"\xff")


def test_read_expected_mac_valid(tmp_path):
    path = tmp_path / "expected.txt"
    path.write_text("AABBCC  file.txt\n", encoding="utf-8")

    assert dgst_cli.read_expected_mac(str(path), 3, "HMAC") == "aabbcc"


def test_read_expected_mac_utf16(tmp_path):
    path = tmp_path / "expected.txt"
    path.write_bytes("AABBCC  file.txt\n".encode("utf-16"))

    assert dgst_cli.read_expected_mac(str(path), 3, "HMAC") == "aabbcc"


def test_read_expected_mac_empty(tmp_path):
    path = tmp_path / "expected.txt"
    path.write_text("   \n", encoding="utf-8")

    with pytest.raises(ValueError, match="пуст"):
        dgst_cli.read_expected_mac(str(path), 3, "HMAC")


@pytest.mark.parametrize("value", ["abc", "zzzzzz", "aabb"])
def test_read_expected_mac_invalid(value, tmp_path):
    path = tmp_path / "expected.txt"
    path.write_text(value, encoding="utf-8")

    with pytest.raises(ValueError, match="корректного"):
        dgst_cli.read_expected_mac(str(path), 3, "HMAC")


def test_read_expected_mac_missing_file(tmp_path):
    with pytest.raises(OSError, match="не найден"):
        dgst_cli.read_expected_mac(
            str(tmp_path / "missing.txt"), 32, "HMAC"
        )


def test_write_result_stdout(capsys):
    dgst_cli.write_result("abcd  file.txt", None)

    assert capsys.readouterr().out == "abcd  file.txt\n"


def test_write_result_file(tmp_path):
    path = tmp_path / "result.txt"

    dgst_cli.write_result("abcd  file.txt", str(path))

    assert path.read_text(encoding="utf-8") == "abcd  file.txt\n"


def test_write_result_error(monkeypatch):
    def fake_open(*args, **kwargs):
        raise OSError("write error")

    monkeypatch.setattr(builtins, "open", fake_open)

    with pytest.raises(OSError, match="Не удалось записать"):
        dgst_cli.write_result("abcd", "result.txt")


def test_run_dgst_hash_success(tmp_path, capsys):
    path = tmp_path / "data.txt"
    path.write_bytes(b"abc")

    result = dgst_cli.run_dgst(
        ["--algorithm", "sha256", "--input", str(path)]
    )

    output = capsys.readouterr()

    assert result == 0
    assert hashlib.sha256(b"abc").hexdigest() in output.out


def test_run_dgst_hash_error(tmp_path, capsys):
    result = dgst_cli.run_dgst(
        [
            "--algorithm", "sha256",
            "--input", str(tmp_path / "missing.txt"),
        ]
    )

    output = capsys.readouterr()

    assert result == 1
    assert output.err


def test_run_dgst_hmac_success(tmp_path, capsys):
    path = tmp_path / "data.txt"
    path.write_bytes(b"abc")
    key = b"secret"

    result = dgst_cli.run_dgst(
        [
            "--hmac",
            "--algorithm", "sha256",
            "--key", key.hex(),
            "--input", str(path),
        ]
    )

    output = capsys.readouterr()
    expected = hmac.new(key, b"abc", hashlib.sha256).hexdigest()

    assert result == 0
    assert expected in output.out


def test_run_dgst_hmac_verify_success(tmp_path, capsys):
    path = tmp_path / "data.txt"
    path.write_bytes(b"abc")
    key = b"secret"

    expected = hmac.new(key, b"abc", hashlib.sha256).hexdigest()
    verify_path = tmp_path / "expected.txt"
    verify_path.write_text(expected + "\n", encoding="utf-8")

    result = dgst_cli.run_dgst(
        [
            "--hmac",
            "--algorithm", "sha256",
            "--key", key.hex(),
            "--input", str(path),
            "--verify", str(verify_path),
        ]
    )

    output = capsys.readouterr()

    assert result == 0
    assert "verification successful" in output.out


def test_run_dgst_hmac_verify_failure(tmp_path, capsys):
    path = tmp_path / "data.txt"
    path.write_bytes(b"abc")
    verify_path = tmp_path / "expected.txt"
    verify_path.write_text("00" * 32, encoding="utf-8")

    result = dgst_cli.run_dgst(
        [
            "--hmac",
            "--algorithm", "sha256",
            "--key", "123456",
            "--input", str(path),
            "--verify", str(verify_path),
        ]
    )

    output = capsys.readouterr()

    assert result == 1
    assert "verification failed" in output.err


def test_run_dgst_cmac_success(tmp_path, capsys):
    path = tmp_path / "data.txt"
    path.write_bytes(b"abc")

    key = "2b7e151628aed2a6abf7158809cf4f3c"

    result = dgst_cli.run_dgst(
        [
            "--cmac",
            "--key", key,
            "--input", str(path),
        ]
    )

    output = capsys.readouterr()

    assert result == 0
    assert output.out


def test_run_dgst_cmac_verify_success(tmp_path, capsys):
    path = tmp_path / "data.txt"
    path.write_bytes(b"abc")
    key = "2b7e151628aed2a6abf7158809cf4f3c"

    expected = dgst_cli.compute_cmac(bytes.fromhex(key), str(path))
    verify_path = tmp_path / "expected.txt"
    verify_path.write_text(expected + "\n", encoding="utf-8")

    result = dgst_cli.run_dgst(
        [
            "--cmac",
            "--key", key,
            "--input", str(path),
            "--verify", str(verify_path),
        ]
    )

    output = capsys.readouterr()

    assert result == 0
    assert "verification successful" in output.out


def test_run_dgst_invalid_mac_key(tmp_path, capsys):
    path = tmp_path / "data.txt"
    path.write_bytes(b"abc")

    result = dgst_cli.run_dgst(
        [
            "--hmac",
            "--algorithm", "sha256",
            "--key", "xyz",
            "--input", str(path),
        ]
    )

    output = capsys.readouterr()

    assert result == 1
    assert output.err


def test_run_dgst_invalid_cmac_key_length(tmp_path, capsys):
    path = tmp_path / "data.txt"
    path.write_bytes(b"abc")

    result = dgst_cli.run_dgst(
        [
            "--cmac",
            "--key", "aabb",
            "--input", str(path),
        ]
    )

    output = capsys.readouterr()

    assert result == 1
    assert output.err


def test_validate_args_hmac_without_key():
    parser = dgst_cli.build_dgst_parser()
    args = parser.parse_args([
        "--hmac",
        "--algorithm", "sha256",
        "--input", "file.txt",
    ])

    with pytest.raises(SystemExit):
        dgst_cli.validate_args(parser, args)


def test_validate_args_cmac_without_key():
    parser = dgst_cli.build_dgst_parser()
    args = parser.parse_args([
        "--cmac",
        "--input", "file.txt",
    ])

    with pytest.raises(SystemExit):
        dgst_cli.validate_args(parser, args)


def test_validate_args_key_without_mac():
    parser = dgst_cli.build_dgst_parser()
    args = parser.parse_args([
        "--algorithm", "sha256",
        "--input", "file.txt",
        "--key", "aabb",
    ])

    with pytest.raises(SystemExit):
        dgst_cli.validate_args(parser, args)


def test_validate_args_verify_without_mac():
    parser = dgst_cli.build_dgst_parser()
    args = parser.parse_args([
        "--algorithm", "sha256",
        "--input", "file.txt",
        "--verify", "expected.txt",
    ])

    with pytest.raises(SystemExit):
        dgst_cli.validate_args(parser, args)


def test_validate_args_verify_with_output():
    parser = dgst_cli.build_dgst_parser()
    args = parser.parse_args([
        "--hmac",
        "--algorithm", "sha256",
        "--key", "aabb",
        "--input", "file.txt",
        "--verify", "expected.txt",
        "--output", "result.txt",
    ])

    with pytest.raises(SystemExit):
        dgst_cli.validate_args(parser, args)


def test_validate_args_algorithm_required():
    parser = dgst_cli.build_dgst_parser()
    args = parser.parse_args([
        "--input", "file.txt",
    ])

    with pytest.raises(SystemExit):
        dgst_cli.validate_args(parser, args)


@pytest.mark.parametrize(
    "error",
    [
        PermissionError("access denied"),
        OSError("read error"),
    ],
)
def test_read_expected_mac_file_errors(monkeypatch, error):
    def fake_open(*args, **kwargs):
        raise error

    monkeypatch.setattr(builtins, "open", fake_open)

    with pytest.raises(OSError):
        dgst_cli.read_expected_mac("expected.txt", 32, "HMAC")
