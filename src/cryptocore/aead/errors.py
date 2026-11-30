class AuthenticationError(Exception):

    def __init__(self, message: str = "AAD mismatch or ciphertext tampered"):
        super().__init__(message)


class NonceReuseError(ValueError):
    """Попытка повторно зашифровать данные с тем же явно заданным nonce."""
