"""Исключения аутентифицированного шифрования."""

class AuthenticationError(Exception):
    """Ошибка аутентификации: тег не совпал (изменён шифртекст, AAD или неверный ключ).

    Выбрасывается ДО возврата какого-либо открытого текста.
    """

    def __init__(self, message: str = "AAD mismatch or ciphertext tampered"):
        """Создаёт исключение.

        Args:
            message: текст сообщения (не содержит секретных данных).
        """
        super().__init__(message)


class NonceReuseError(ValueError):
    """Попытка повторно зашифровать данные с тем же явно заданным nonce."""
