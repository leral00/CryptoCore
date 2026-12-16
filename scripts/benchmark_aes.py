import argparse
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cryptocore.modes.cbc import decrypt_cbc, encrypt_cbc
from cryptocore.modes.cfb import decrypt_cfb, encrypt_cfb
from cryptocore.modes.ctr import crypt_ctr
from cryptocore.modes.ecb import decrypt_ecb, encrypt_ecb
from cryptocore.modes.gcm import gcm_decrypt, gcm_encrypt
from cryptocore.modes.ofb import crypt_ofb

KEY = bytes(range(16))
IV = bytes(16)


def timed(function):
    started = time.perf_counter()
    result = function()
    return result, time.perf_counter() - started


def main() -> int:
    parser = argparse.ArgumentParser(description="Бенчмарк режимов AES.")
    parser.add_argument("--size-kb", type=int, default=256, help="Размер данных, КБ (по умолчанию 256).")
    args = parser.parse_args()
    data = os.urandom(args.size_kb * 1024)
    size_mb = len(data) / 1024 / 1024

    cases = [
        ("ECB", lambda: encrypt_ecb(data, KEY), lambda c: decrypt_ecb(c, KEY)),
        ("CBC", lambda: encrypt_cbc(data, KEY, IV), lambda c: decrypt_cbc(c, KEY, IV)),
        ("CFB", lambda: encrypt_cfb(data, KEY, IV), lambda c: decrypt_cfb(c, KEY, IV)),
        ("OFB", lambda: crypt_ofb(data, KEY, IV), lambda c: crypt_ofb(c, KEY, IV)),
        ("CTR", lambda: crypt_ctr(data, KEY, IV), lambda c: crypt_ctr(c, KEY, IV)),
    ]

    print(f"Данные: {args.size_kb} КБ\n")
    print("| Режим | Шифрование, МБ/с | Расшифрование, МБ/с |")
    print("|---|---|---|")

    for name, encrypt, decrypt in cases:
        encrypted, t_enc = timed(encrypt)
        decrypted, t_dec = timed(lambda: decrypt(encrypted))
        assert decrypted[:len(data)] == data
        print(f"| {name} | {size_mb / t_enc:.2f} | {size_mb / t_dec:.2f} |")

    (ciphertext, tag), t_enc = timed(lambda: gcm_encrypt(KEY, bytes(12), data, b"aad"))
    decrypted, t_dec = timed(lambda: gcm_decrypt(KEY, bytes(12), ciphertext, tag, b"aad"))
    assert decrypted == data
    print(f"| GCM | {size_mb / t_enc:.2f} | {size_mb / t_dec:.2f} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
