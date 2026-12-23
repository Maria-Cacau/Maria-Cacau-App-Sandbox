"""Cifras falsas dos testes de armazenamento: reversíveis e sem depender do sistema."""

from maria_cacau.core.storage._cipher import FileCipher


class ReversingCipher(FileCipher):
    """Fake: cifra invertendo os bytes e somando `!` no fim; só decifra o que ela mesma cifrou."""

    def encrypt(self, data: bytes) -> bytes:
        return data[::-1] + b"!"

    def decrypt(self, data: bytes) -> bytes:
        if not data.endswith(b"!"):
            raise OSError("dado de outro usuário")
        return data[:-1][::-1]


class FixedOutputCipher(FileCipher):
    """Stub: decifra sempre para `output`, seja qual for a entrada."""

    def __init__(self, output: bytes) -> None:
        self._output = output

    def encrypt(self, data: bytes) -> bytes:
        return data

    def decrypt(self, data: bytes) -> bytes:
        return self._output


class ExplodingCipher(FileCipher):
    """Stub: decifrar levanta o erro dado."""

    def __init__(self, error: Exception) -> None:
        self._error = error

    def encrypt(self, data: bytes) -> bytes:
        return data

    def decrypt(self, data: bytes) -> bytes:
        raise self._error
