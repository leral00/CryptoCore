"""Внутренний ускоренный цикл SHA-256 для итераций PBKDF2 (не публичный API)."""

from __future__ import annotations

from ..hash.sha256 import _K

_MASK = "0xFFFFFFFF"

_PAD_WORDS = ("0x80000000", "0", "0", "0", "0", "0", "0", "768")

_DOUBLE = "0x100000001"


def _emit_compression(lines: list, indent: str, init: str, out: str) -> None:
    """Генерирует развёрнутый код одного сжатия SHA-256 для второго блока HMAC."""
    for index in range(8, 16):
        lines.append(f"{indent}w{index} = {_PAD_WORDS[index - 8]}")

    for i in range(16, 64):
        lines.append(f"{indent}y = w{i - 15} * {_DOUBLE}")
        lines.append(f"{indent}z = w{i - 2} * {_DOUBLE}")
        lines.append(
            f"{indent}w{i} = (w{i - 16} + ((y >> 7) ^ (y >> 18) ^ (w{i - 15} >> 3)) + w{i - 7} "
            f"+ ((z >> 17) ^ (z >> 19) ^ (w{i - 2} >> 10))) & {_MASK}"
        )

    names = list("abcdefgh")
    lines.append(
        f"{indent}a, b, c, d, e, f, g, h = "
        + ", ".join(f"{init}{k}" for k in range(8))
    )

    for i in range(64):
        a, b, c, d, e, f, g, h = names
        lines.append(f"{indent}y = {e} * {_DOUBLE}")
        lines.append(
            f"{indent}x1 = {h} + ((y >> 6) ^ (y >> 11) ^ (y >> 25)) "
            f"+ ({g} ^ ({e} & ({f} ^ {g}))) + {_K[i]} + w{i}"
        )
        lines.append(f"{indent}y = {a} * {_DOUBLE}")
        lines.append(
            f"{indent}x2 = ((y >> 2) ^ (y >> 13) ^ (y >> 22)) "
            f"+ (({a} & {b}) | ({c} & ({a} | {b})))"
        )
        lines.append(f"{indent}{d} = ({d} + x1) & {_MASK}")
        lines.append(f"{indent}{h} = (x1 + x2) & {_MASK}")
        names = [h] + names[:7]

    for k in range(8):
        lines.append(f"{indent}{out}{k} = ({init}{k} + {names[k]}) & {_MASK}")


def _build_source() -> str:
    """Собирает исходный код функции ``iterate`` (развёрнутые итерации PBKDF2)."""
    header = (
        "def iterate(count, "
        + ", ".join(f"i{k}" for k in range(8)) + ", "
        + ", ".join(f"o{k}" for k in range(8)) + ", "
        + ", ".join(f"u{k}" for k in range(8))
        + "):\n"
    )

    lines = [header.rstrip("\n")]
    lines.append("    " + ", ".join(f"t{k}" for k in range(8)) + " = "
                 + ", ".join(f"u{k}" for k in range(8)))
    lines.append("    for _ in range(count - 1):")

    for k in range(8):
        lines.append(f"        w{k} = u{k}")
    _emit_compression(lines, "        ", "i", "r")

    for k in range(8):
        lines.append(f"        w{k} = r{k}")
    _emit_compression(lines, "        ", "o", "u")

    for k in range(8):
        lines.append(f"        t{k} ^= u{k}")

    lines.append("    return " + ", ".join(f"t{k}" for k in range(8)))
    return "\n".join(line for line in lines if line) + "\n"


def _compile():
    """Компилирует сгенерированный код и возвращает функцию ``iterate``."""
    namespace: dict = {}
    exec(compile(_build_source(), "<cryptocore.kdf._sha256_fast>", "exec"), namespace)
    return namespace["iterate"]


iterate = _compile()
iterate.__doc__ = (
    "iterate(count, *inner_state(8), *outer_state(8), *u1_words(8)) -> 8 слов T.\n\n"
    "T = U1 xor U2 xor ... xor U_count для одного блока PBKDF2; слова — "
    "32-битные целые (big-endian представление дайджеста SHA-256)."
)
