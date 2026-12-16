import argparse
import tracemalloc

import pytest

from cryptocore import derive_cli, dgst_cli


def test_wipe_zeroes_buffer_in_place():
    buffer = bytearray(b"super secret password")
    original_id = id(buffer)

    derive_cli._wipe(buffer)

    assert id(buffer) == original_id
    assert len(buffer) == len(b"super secret password")
    assert set(buffer) == {0}


def test_derive_wipes_password_buffer_after_success(monkeypatch, capsys):
    seen = []
    real_wipe = derive_cli._wipe

    def spy(buffer):
        seen.append((bytes(buffer), buffer))
        real_wipe(buffer)

    monkeypatch.setattr(derive_cli, "_wipe", spy)

    code = derive_cli.run_derive(["--password", "hunter2-password", "--salt", "00" * 16,
                                  "--iterations", "1", "--length", "16"])

    assert code == 0
    assert len(seen) == 1
    before, buffer = seen[0]
    assert before == b"hunter2-password"
    assert set(buffer) == {0}, "буфер пароля должен быть обнулён"


def test_derive_wipes_password_buffer_even_on_error(monkeypatch):
    seen = []
    real_wipe = derive_cli._wipe
    monkeypatch.setattr(derive_cli, "_wipe", lambda b: (seen.append(b), real_wipe(b)))

    code = derive_cli.run_derive(["--password", "pw", "--salt", "00" * 16,
                                  "--iterations", "1", "--length", "16",
                                  "--output", "/nonexistent-dir/zzz/key.bin"])

    assert code == 1
    assert seen and set(seen[0]) == {0}


def test_password_is_not_echoed(tmp_path, capsys):
    secret = "Tr0ub4dor&3-unique-marker"
    derive_cli.run_derive(["--password", secret, "--salt", "00" * 16,
                           "--iterations", "1", "--length", "16"])
    captured = capsys.readouterr()

    assert secret not in captured.out
    assert secret not in captured.err


def test_hashing_is_streamed_with_bounded_memory(tmp_path):
    path = tmp_path / "big.bin"
    size = 3 * 1024 * 1024
    with open(path, "wb") as file:
        file.write(b"\xa5" * size)

    tracemalloc.start()
    try:
        digest = dgst_cli.compute_digest("sha256", str(path))
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    import hashlib
    assert digest == hashlib.sha256(b"\xa5" * size).hexdigest()
    assert peak < size // 3, f"пик {peak} байт слишком велик для потоковой обработки"


def test_hmac_is_streamed_with_bounded_memory(tmp_path):
    path = tmp_path / "big.bin"
    size = 2 * 1024 * 1024
    path.write_bytes(b"\x5a" * size)

    tracemalloc.start()
    try:
        dgst_cli.compute_hmac("sha256", b"key", str(path))
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert peak < size // 3
