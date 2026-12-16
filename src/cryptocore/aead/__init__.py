"""Аутентифицированное шифрование (AEAD): Encrypt-then-MAC и исключения."""

from .errors import AuthenticationError, NonceReuseError
from .etm import EncryptThenMAC, derive_key

__all__ = ["AuthenticationError", "NonceReuseError", "EncryptThenMAC", "derive_key"]
