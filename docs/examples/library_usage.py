import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from cryptocore.aead import AuthenticationError, EncryptThenMAC
from cryptocore.aes import decrypt_block, encrypt_block
from cryptocore.csprng import generate_iv, generate_key, generate_random_bytes
from cryptocore.hash import new_hasher
from cryptocore.kdf import derive_key, pbkdf2_hmac_sha256
from cryptocore.mac import CMAC, HMAC
from cryptocore.modes.cbc import decrypt_cbc, encrypt_cbc
from cryptocore.modes.ctr import crypt_ctr
from cryptocore.modes.gcm import gcm_decrypt, gcm_encrypt


def main() -> None:
    # 1. Блок AES (FIPS-197, приложение C)
    key = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
    block = bytes.fromhex("00112233445566778899aabbccddeeff")
    assert encrypt_block(key, block).hex() == "69c4e0d86a7b0430d8cdb78070b4c55a"
    assert decrypt_block(key, encrypt_block(key, block)) == block
    print("1. AES-блок: OK")

    # 2. CBC и CTR со случайным IV
    key, iv = generate_key(), generate_iv()
    assert decrypt_cbc(encrypt_cbc(b"hello CBC", key, iv), key, iv) == b"hello CBC"
    assert crypt_ctr(crypt_ctr(b"hello CTR", key, iv), key, iv) == b"hello CTR"
    print("2. CBC/CTR: OK")

    # 3. GCM с ассоциированными данными
    nonce = generate_random_bytes(12)
    ciphertext, tag = gcm_encrypt(key, nonce, b"secret", aad=b"header-v1")
    assert gcm_decrypt(key, nonce, ciphertext, tag, aad=b"header-v1") == b"secret"
    try:
        gcm_decrypt(key, nonce, ciphertext, tag, aad=b"header-v2")
    except AuthenticationError:
        print("3. GCM: подмена AAD обнаружена")

    # 4. Хеши, HMAC, CMAC
    hasher = new_hasher("sha256")
    hasher.update(b"abc")
    assert hasher.hexdigest().startswith("ba7816bf")
    tag = HMAC(b"key", "sha256").compute(b"message")
    assert HMAC(b"key", "sha256").verify(tag, b"message")
    assert CMAC(bytes(16)).verify(CMAC(bytes(16)).compute(b"m"), b"m")
    print("4. SHA-256/HMAC/CMAC: OK")

    # 5. Пароль -> ключ, затем иерархия ключей
    salt = generate_random_bytes(16)
    master = pbkdf2_hmac_sha256("correct horse", salt, 1000, 32)
    enc_key, mac_key = derive_key(master, "encryption", 16), derive_key(master, "authentication", 32)
    assert enc_key != mac_key[:16]
    print("5. PBKDF2 + derive_key: OK")

    # 6. Encrypt-then-MAC
    etm = EncryptThenMAC(master)
    blob = etm.encrypt(b"payload", aad=b"v1")
    assert etm.decrypt(blob, aad=b"v1") == b"payload"
    print("6. Encrypt-then-MAC: OK")


if __name__ == "__main__":
    main()
