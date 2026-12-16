"""Чтение и запись двоичных файлов с понятными сообщениями об ошибках.

Все функции переводят системные ошибки в ``OSError`` с сообщением на
русском языке.
"""

from pathlib import Path


def read_binary_file(path: str) -> bytes:
    """Читает файл целиком.

    Args:
        path: путь к файлу.

    Returns:
        bytes: содержимое.

    Raises:
        OSError: файла нет, нет прав или ошибка чтения.
    """
    file_path = Path(path)

    try:
        with file_path.open("rb") as file:
            return file.read()
    except FileNotFoundError:
        raise OSError(f"Входной файл не найден: {path}")
    except PermissionError:
        raise OSError(f"Нет доступа к входному файлу: {path}")
    except OSError as error:
        raise OSError(f"Не удалось прочитать файл '{path}': {error}")


def write_binary_file(path: str, data: bytes) -> None:
    """Записывает данные в файл (перезаписывая его).

    Args:
        path: путь.
        data: данные.

    Raises:
        OSError: нет прав или ошибка записи.
    """
    file_path = Path(path)

    try:
        with file_path.open("wb") as file:
            file.write(data)
    except PermissionError:
        raise OSError(f"Нет доступа для записи в файл: {path}")
    except OSError as error:
        raise OSError(f"Не удалось записать файл '{path}': {error}")


def write_binary_file_atomic(path: str, data: bytes) -> None:
    """Записывает файл атомарно (временный файл + ``os.replace``).

    При ошибке целевой файл остаётся прежним, временный файл удаляется.

    Args:
        path: путь.
        data: данные.

    Raises:
        OSError: нет прав или ошибка записи.
    """
    import os
    import tempfile

    file_path = Path(path)
    temp_name = None

    try:
        descriptor, temp_name = tempfile.mkstemp(
            dir=str(file_path.parent), prefix=f".{file_path.name}.", suffix=".tmp"
        )

        with os.fdopen(descriptor, "wb") as file:
            file.write(data)

        os.replace(temp_name, file_path)
        temp_name = None
    except PermissionError:
        raise OSError(f"Нет доступа для записи в файл: {path}")
    except OSError as error:
        raise OSError(f"Не удалось записать файл '{path}': {error}")
    finally:
        if temp_name is not None and os.path.exists(temp_name):
            os.remove(temp_name)
