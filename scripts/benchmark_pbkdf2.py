import argparse
import hashlib
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cryptocore.kdf import pbkdf2_hmac_sha256

PASSWORD = b"benchmark-password"
SALT = bytes(range(16))
LENGTH = 32


def main() -> int:
    parser = argparse.ArgumentParser(description="Время PBKDF2-HMAC-SHA256 при разном числе итераций.")
    parser.add_argument("--iterations", type=int, nargs="+", default=[10_000, 100_000, 1_000_000],
                        help="Числа итераций (по умолчанию 10000 100000 1000000).")
    parser.add_argument("--length", type=int, default=LENGTH, help="Длина ключа в байтах.")
    args = parser.parse_args()

    print("| Итераций | CryptoCore, с | мкс на итерацию | hashlib, с | Медленнее в | Совпадение с hashlib |")
    print("|---|---|---|---|---|---|")

    for iterations in args.iterations:
        started = time.perf_counter()
        ours = pbkdf2_hmac_sha256(PASSWORD, SALT, iterations, args.length)
        ours_time = time.perf_counter() - started

        started = time.perf_counter()
        reference = hashlib.pbkdf2_hmac("sha256", PASSWORD, SALT, iterations, args.length)
        system_time = max(time.perf_counter() - started, 1e-9)

        same = "да" if ours == reference else "НЕТ"
        blocks = (args.length + 31) // 32
        per_iteration = ours_time / (iterations * blocks) * 1e6

        print(f"| {iterations:,} | {ours_time:.2f} | {per_iteration:.0f} | {system_time:.4f} | "
              f"{ours_time / system_time:,.0f}x | {same} |", flush=True)

        if ours != reference:
            return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
