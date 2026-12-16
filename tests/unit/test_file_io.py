import os
import stat

import pytest

from cryptocore.file_io import read_binary_file, write_binary_file, write_binary_file_atomic

IS_ROOT = hasattr(os, "geteuid") and os.geteuid() == 0


def test_write_and_read_roundtrip(tmp_path):
    path = tmp_path / "f.bin"
    data = bytes(range(256)) * 10

    write_binary_file(str(path), data)

    assert read_binary_file(str(path)) == data


def test_empty_file(tmp_path):
    path = tmp_path / "empty.bin"
    write_binary_file(str(path), b"")
    assert read_binary_file(str(path)) == b""


def test_write_overwrites(tmp_path):
    path = tmp_path / "f.bin"
    write_binary_file(str(path), b"old content")
    write_binary_file(str(path), b"new")
    assert path.read_bytes() == b"new"


def test_atomic_write_creates_and_replaces(tmp_path):
    path = tmp_path / "a.bin"
    write_binary_file_atomic(str(path), b"first")
    write_binary_file_atomic(str(path), b"second")

    assert path.read_bytes() == b"second"
    assert [p.name for p in tmp_path.iterdir()] == ["a.bin"], "временные файлы не должны оставаться"


def test_atomic_write_failure_keeps_original(tmp_path, monkeypatch):
    path = tmp_path / "a.bin"
    path.write_bytes(b"original")

    def boom(src, dst):
        raise OSError("simulated failure")

    monkeypatch.setattr(os, "replace", boom)

    with pytest.raises(OSError):
        write_binary_file_atomic(str(path), b"new data")

    assert path.read_bytes() == b"original"
    assert [p.name for p in tmp_path.iterdir()] == ["a.bin"]


def test_read_missing_file(tmp_path):
    with pytest.raises(OSError):
        read_binary_file(str(tmp_path / "missing.bin"))


def test_read_directory(tmp_path):
    with pytest.raises(OSError):
        read_binary_file(str(tmp_path))


def test_write_into_missing_directory(tmp_path):
    with pytest.raises(OSError):
        write_binary_file(str(tmp_path / "no" / "f.bin"), b"x")
    with pytest.raises(OSError):
        write_binary_file_atomic(str(tmp_path / "no" / "f.bin"), b"x")


@pytest.mark.skipif(IS_ROOT or os.name == "nt", reason="права доступа не проверяются для root/Windows")
def test_permission_errors(tmp_path):
    secret = tmp_path / "secret.bin"
    secret.write_bytes(b"x")
    secret.chmod(0)
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(stat.S_IRUSR | stat.S_IXUSR)
    try:
        with pytest.raises(OSError):
            read_binary_file(str(secret))
        with pytest.raises(OSError):
            write_binary_file(str(locked / "f.bin"), b"x")
        with pytest.raises(OSError):
            write_binary_file_atomic(str(locked / "f.bin"), b"x")
    finally:
        secret.chmod(stat.S_IRWXU)
        locked.chmod(stat.S_IRWXU)
