from __future__ import annotations

from ..csprng import generate_random_bytes
from ..mac.hmac import HMAC, constant_time_equal
from ..modes.ctr import crypt_ctr
from .errors import AuthenticationError
from .utils import iter_chunks

IV_SIZE = 16
ENC_KEY_SIZE = 16
MAC_KEY_SIZE = 32
TAG_SIZE = 32

_LABEL_ENC = b"cryptocore-etm-enc"
_LABEL_MAC = b"cryptocore-etm-mac"


def derive_key(master_key: bytes, label: bytes, length: int) -> bytes:
    if length <= 0 or length > 255 * 32:
        raise ValueError("Недопустимая длина выводимого ключа.")

    output = b""
    previous = b""
    counter = 1

    while len(output) < length:
        mac = HMAC(master_key, "sha256")
        mac.update(previous + label + bytes([counter]))
        previous = mac.digest()
        output += previous
        counter += 1

    return output[:length]


class EncryptThenMAC:

    def __init__(self, master_key: bytes):
        if not isinstance(master_key, (bytes, bytearray, memoryview)):
            raise TypeError("Ключ должен быть bytes.")

        master_key = bytes(master_key)

        if len(master_key) < 16:
            raise ValueError("Мастер-ключ должен быть не короче 16 байт.")

        self._enc_key = derive_key(master_key, _LABEL_ENC, ENC_KEY_SIZE)
        self._mac_key = derive_key(master_key, _LABEL_MAC, MAC_KEY_SIZE)

    def _tag(self, iv: bytes, ciphertext: bytes, aad) -> bytes:
        mac = HMAC(self._mac_key, "sha256")
        mac.update(iv)
        mac.update(ciphertext)

        aad_len = 0

        for chunk in iter_chunks(aad):
            mac.update(chunk)
            aad_len += len(chunk)

        mac.update(aad_len.to_bytes(8, "big"))
        return mac.digest()

    def encrypt(self, plaintext: bytes, aad=b"", iv: bytes | None = None) -> bytes:
        if iv is None:
            iv = generate_random_bytes(IV_SIZE)
        elif len(iv) != IV_SIZE:
            raise ValueError("IV должен иметь размер 16 байт.")

        ciphertext = crypt_ctr(bytes(plaintext), self._enc_key, bytes(iv))
        return iv + ciphertext + self._tag(iv, ciphertext, aad)

    def decrypt(self, data: bytes, aad=b"") -> bytes:
        data = bytes(data)

        if len(data) < IV_SIZE + TAG_SIZE:
            raise ValueError(
                "Данные слишком короткие: ожидаются IV (16 байт), шифртекст и тег (32 байта)."
            )

        iv = data[:IV_SIZE]
        ciphertext = data[IV_SIZE:-TAG_SIZE]
        tag = data[-TAG_SIZE:]

        if not constant_time_equal(self._tag(iv, ciphertext, aad), tag):
            raise AuthenticationError()

        return crypt_ctr(ciphertext, self._enc_key, iv)
