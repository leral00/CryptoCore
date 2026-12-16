import os
import stat

import pytest

from cli_helpers import (AAD, KEY, OTHER_KEY, decrypt_file, encrypt_file,
                         run_cryptocore, text)

IS_ROOT = hasattr(os, "geteuid") and os.geteuid() == 0


def _assert_clean_error(result):
    assert result.returncode != 0
    assert "Traceback" not in text(result.stderr)
    assert text(result.stderr).strip()


@pytest.fixture
def plain(tmp_path):
    path = tmp_path / "plain.txt"
    path.write_bytes(b"negative tests payload" * 5)
    return path


# Неверные входные данные

@pytest.mark.parametrize("bad_key", [
    "00", "00112233445566778899aabbccddee", "00112233445566778899aabbccddeeff00",
    "zz112233445566778899aabbccddeeff", "",
])
def test_invalid_key_is_rejected(tmp_path, plain, bad_key):
    result = encrypt_file("cbc", plain, tmp_path / "o.enc", key=bad_key)
    _assert_clean_error(result)
    assert not (tmp_path / "o.enc").exists()


@pytest.mark.parametrize("bad_iv", ["00", "zz" * 16, "00" * 15, "00" * 17])
def test_invalid_iv_on_decrypt_is_rejected(tmp_path, plain, bad_iv):
    enc = tmp_path / "e.bin"
    assert encrypt_file("cbc", plain, enc).returncode == 0

    result = decrypt_file("cbc", enc, tmp_path / "d.bin", extra=["--iv", bad_iv])
    _assert_clean_error(result)


def test_unknown_mode_and_algorithm_are_rejected(tmp_path, plain):
    bad_mode = run_cryptocore("--algorithm", "aes", "--mode", "xts", "--encrypt",
                              "--key", KEY, "--input", str(plain))
    bad_algorithm = run_cryptocore("--algorithm", "des", "--mode", "cbc", "--encrypt",
                                   "--key", KEY, "--input", str(plain))
    assert bad_mode.returncode != 0
    assert bad_algorithm.returncode != 0


def test_missing_required_arguments():
    assert run_cryptocore().returncode != 0
    assert run_cryptocore("--algorithm", "aes", "--mode", "cbc").returncode != 0


def test_encrypt_and_decrypt_together_rejected(tmp_path, plain):
    result = run_cryptocore("--algorithm", "aes", "--mode", "cbc", "--encrypt", "--decrypt",
                            "--key", KEY, "--input", str(plain))
    assert result.returncode != 0


def test_truncated_ciphertext_rejected(tmp_path):
    short = tmp_path / "short.bin"
    short.write_bytes(b"\x00" * 5)

    for mode in ("cbc", "gcm", "etm"):
        result = decrypt_file(mode, short, tmp_path / "out.bin")
        _assert_clean_error(result)
        assert not (tmp_path / "out.bin").exists()


def test_aad_not_allowed_for_non_aead_mode(tmp_path, plain):
    _assert_clean_error(encrypt_file("cbc", plain, tmp_path / "o", aad=AAD))


def test_dgst_invalid_arguments(tmp_path, plain):
    key_without_hmac = run_cryptocore("dgst", "--algorithm", "sha256", "--key", "aa" * 16,
                                      "--input", str(plain))
    hmac_without_key = run_cryptocore("dgst", "--algorithm", "sha256", "--hmac",
                                      "--input", str(plain))
    bad_cmac_key = run_cryptocore("dgst", "--cmac", "--key", "aa" * 8, "--input", str(plain))
    odd_hex_key = run_cryptocore("dgst", "--algorithm", "sha256", "--hmac", "--key", "abc",
                                 "--input", str(plain))
    unknown = run_cryptocore("dgst", "--algorithm", "md5", "--input", str(plain))

    for result in (key_without_hmac, hmac_without_key, bad_cmac_key, odd_hex_key, unknown):
        _assert_clean_error(result)


@pytest.mark.parametrize("extra", [
    ["--iterations", "0"], ["--iterations", "-5"], ["--length", "0"], ["--length", "-1"],
    ["--salt", ""], ["--iterations", "abc"],
])
def test_derive_invalid_parameters(extra):
    result = run_cryptocore("derive", "--password", "pw", *extra)
    _assert_clean_error(result)


# Провал аутентификации

@pytest.mark.parametrize("mode", ["gcm", "etm"])
def test_tampered_ciphertext_yields_no_output(tmp_path, plain, mode):
    enc = tmp_path / "e.bin"
    assert encrypt_file(mode, plain, enc, aad=AAD).returncode == 0

    raw = bytearray(enc.read_bytes())
    for position in (0, 12 if mode == "gcm" else 16, len(raw) // 2, len(raw) - 1):
        tampered = bytearray(raw)
        tampered[position] ^= 0x01
        bad = tmp_path / "bad.bin"
        bad.write_bytes(tampered)
        out = tmp_path / "out.bin"

        result = decrypt_file(mode, bad, out, aad=AAD)

        _assert_clean_error(result)
        assert not out.exists(), f"позиция {position}: выходной файл не должен создаваться"


@pytest.mark.parametrize("mode", ["gcm", "etm"])
def test_wrong_aad_and_wrong_key_yield_no_output(tmp_path, plain, mode):
    enc = tmp_path / "e.bin"
    assert encrypt_file(mode, plain, enc, aad=AAD).returncode == 0

    out = tmp_path / "out.bin"
    _assert_clean_error(decrypt_file(mode, enc, out, aad="aabbccddeeff00"))
    assert not out.exists()
    _assert_clean_error(decrypt_file(mode, enc, out, aad=None))
    assert not out.exists()
    _assert_clean_error(decrypt_file(mode, enc, out, key=OTHER_KEY, aad=AAD))
    assert not out.exists()


def test_failed_auth_does_not_overwrite_existing_output(tmp_path, plain):
    enc = tmp_path / "e.bin"
    assert encrypt_file("gcm", plain, enc, aad=AAD).returncode == 0
    out = tmp_path / "out.bin"
    out.write_bytes(b"precious")

    assert decrypt_file("gcm", enc, out, aad="00").returncode != 0
    assert out.read_bytes() == b"precious"


def test_mac_verification_failures(tmp_path):
    msg = tmp_path / "m.bin"
    msg.write_bytes(b"data")
    bad_mac = tmp_path / "bad.mac"

    bad_mac.write_text("00" * 32 + "\n")
    wrong = run_cryptocore("dgst", "--algorithm", "sha256", "--hmac", "--key", "aa" * 16,
                           "--input", str(msg), "--verify", str(bad_mac))
    assert wrong.returncode == 1

    bad_mac.write_text("not-hex\n")
    garbage = run_cryptocore("dgst", "--algorithm", "sha256", "--hmac", "--key", "aa" * 16,
                             "--input", str(msg), "--verify", str(bad_mac))
    _assert_clean_error(garbage)

    bad_mac.write_text("")
    empty = run_cryptocore("dgst", "--algorithm", "sha256", "--hmac", "--key", "aa" * 16,
                           "--input", str(msg), "--verify", str(bad_mac))
    _assert_clean_error(empty)


# Ошибки файловой системы

def test_missing_input_file(tmp_path):
    for args in (
        ("--algorithm", "aes", "--mode", "cbc", "--encrypt", "--key", KEY,
         "--input", str(tmp_path / "nope.txt"), "--output", str(tmp_path / "o")),
        ("dgst", "--algorithm", "sha256", "--input", str(tmp_path / "nope.txt")),
        ("dgst", "--cmac", "--key", KEY, "--input", str(tmp_path / "nope.txt")),
    ):
        _assert_clean_error(run_cryptocore(*args))


def test_input_is_directory(tmp_path):
    for args in (
        ("--algorithm", "aes", "--mode", "cbc", "--encrypt", "--key", KEY,
         "--input", str(tmp_path), "--output", str(tmp_path / "o")),
        ("dgst", "--algorithm", "sha256", "--input", str(tmp_path)),
    ):
        _assert_clean_error(run_cryptocore(*args))


def test_output_directory_does_not_exist(tmp_path, plain):
    result = encrypt_file("cbc", plain, tmp_path / "no_such_dir" / "out.enc")
    _assert_clean_error(result)

    result = run_cryptocore("dgst", "--algorithm", "sha256", "--input", str(plain),
                            "--output", str(tmp_path / "no_such_dir" / "h.txt"))
    _assert_clean_error(result)


def test_missing_mac_and_password_files(tmp_path, plain):
    result = run_cryptocore("dgst", "--algorithm", "sha256", "--hmac", "--key", "aa" * 16,
                            "--input", str(plain), "--verify", str(tmp_path / "none.mac"))
    _assert_clean_error(result)

    result = run_cryptocore("derive", "--password-file", str(tmp_path / "none.txt"))
    _assert_clean_error(result)

    result = run_cryptocore("derive", "--password-env", "CRYPTOCORE_NO_SUCH_VAR_XYZ")
    _assert_clean_error(result)


@pytest.mark.skipif(IS_ROOT or os.name == "nt", reason="права доступа не проверяются для root/Windows")
def test_unreadable_input_file(tmp_path, plain):
    plain.chmod(0)
    try:
        result = encrypt_file("cbc", plain, tmp_path / "o.enc")
        _assert_clean_error(result)
        _assert_clean_error(run_cryptocore("dgst", "--algorithm", "sha256", "--input", str(plain)))
    finally:
        plain.chmod(stat.S_IRUSR | stat.S_IWUSR)


@pytest.mark.skipif(IS_ROOT or os.name == "nt", reason="права доступа не проверяются для root/Windows")
def test_unwritable_output_directory(tmp_path, plain):
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(stat.S_IRUSR | stat.S_IXUSR)
    try:
        result = encrypt_file("gcm", plain, locked / "out.enc")
        _assert_clean_error(result)
        assert not (locked / "out.enc").exists()
    finally:
        locked.chmod(stat.S_IRWXU)
