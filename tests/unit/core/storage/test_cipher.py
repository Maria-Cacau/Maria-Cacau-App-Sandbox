"""Cifras do arquivo de segredos: DPAPI (Windows), identidade (demais sistemas) e a escolha entre elas.

Cenários:
- DPAPI: ida e volta devolve os mesmos bytes (com acento e tamanhos diferentes); a saída não
  contém o texto original; decifrar lixo levanta `OSError` (só no Windows);
- identidade: cifrar e decifrar devolvem a entrada;
- `default_cipher` escolhe DPAPI no Windows e identidade nos demais sistemas;
- `FileCipher` não é instanciável sem os dois métodos.

Fora deste arquivo: o formato gravado no arquivo e os logs (test_file.py).
"""

import sys

import pytest

from maria_cacau.core.storage import _cipher
from maria_cacau.core.storage._cipher import (
    DPAPICipher,
    FileCipher,
    PlainCipher,
    default_cipher,
)

_windows_only = pytest.mark.skipif(sys.platform != "win32", reason="DPAPI só existe no Windows")


@_windows_only
class TestDPAPICipher:
    @pytest.mark.parametrize("secret", ["token-9137", "senha ção 42 com espaços e mais de trinta caracteres"])
    def test_roundtrip(self, secret: str) -> None:
        """Decifrar o que foi cifrado devolve os bytes originais."""
        # Given
        cipher = DPAPICipher()

        # When
        decrypted = cipher.decrypt(cipher.encrypt(secret.encode("utf-8")))

        # Then
        assert decrypted == secret.encode("utf-8")

    def test_ciphertext_hides_the_plaintext(self) -> None:
        """A saída cifrada difere da entrada e não carrega o texto."""
        # When
        encrypted = DPAPICipher().encrypt(b"token-9137")

        # Then
        assert encrypted != b"token-9137"
        assert b"token-9137" not in encrypted

    def test_garbage_raises_os_error(self) -> None:
        """Bytes que não vieram do DPAPI não decifram."""
        # When / Then
        with pytest.raises(OSError):
            DPAPICipher().decrypt(b"isto nao foi cifrado pelo dpapi")


class TestPlainCipher:
    def test_encrypt_returns_the_input(self) -> None:
        """Sem cifra de verdade, cifrar devolve a entrada."""
        # When / Then
        assert PlainCipher().encrypt(b"abc-17") == b"abc-17"

    def test_decrypt_returns_the_input(self) -> None:
        """Decifrar devolve a entrada."""
        # When / Then
        assert PlainCipher().decrypt(b"xyz-29") == b"xyz-29"


class TestDefaultCipher:
    def test_windows_uses_dpapi(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """No Windows a cifra é o DPAPI."""
        # Given
        monkeypatch.setattr(_cipher.sys, "platform", "win32")

        # When / Then
        assert type(default_cipher()) is DPAPICipher

    @pytest.mark.parametrize("platform", ["darwin", "linux"])
    def test_other_systems_use_plain(self, monkeypatch: pytest.MonkeyPatch, platform: str) -> None:
        """Fora do Windows a cifra é a identidade."""
        # Given
        monkeypatch.setattr(_cipher.sys, "platform", platform)

        # When / Then
        assert type(default_cipher()) is PlainCipher


class TestFileCipher:
    def test_is_abstract(self) -> None:
        """A base não se instancia: cifrar e decifrar são obrigatórios."""
        # When / Then
        with pytest.raises(TypeError):
            FileCipher()  # type: ignore[abstract]
