"""`KeychainStorage`: segredos no cofre do sistema (no teste, um cofre em memória).

Cenários:
- salvar e ler devolve o mesmo texto; chave nunca salva lê nulo;
- apagar devolve verdadeiro se existia e falso se não;
- limpar tudo não apaga nada (o cofre não tem "apagar tudo");
- no ambiente de teste, o cofre usado é o em memória, nunca o do sistema;
- em produção, o cofre escolhido é o do sistema (Windows, macOS ou outro), com o cofre do teste
  nunca ligado.

Fora deste arquivo: a escolha entre cofre e arquivo (SecurityStorage). Os cofres reais de cada sistema
são trocados por dublês: nenhum deles roda em teste.
"""

import sys
import types

import keyring
import pytest

from maria_cacau.core.environment import AppEnvironment
from maria_cacau.core.storage import _keychain
from maria_cacau.core.storage._keychain import KeychainStorage
from maria_cacau.testing import memory_keyring


class TestKeychainStorage:
    def test_uses_the_in_memory_keyring_in_tests(self) -> None:
        """Construir o backend no teste liga o cofre em memória."""
        # When
        KeychainStorage()

        # Then
        assert keyring.get_keyring() is memory_keyring

    def test_roundtrip(self) -> None:
        """O texto lido é o salvo."""
        # Given
        storage = KeychainStorage()

        # When
        storage.save("segredo", "chave")

        # Then
        assert storage.retrieve("chave") == "segredo"

    def test_unknown_key_reads_none(self) -> None:
        """Chave nunca salva lê nulo."""
        # When / Then
        assert KeychainStorage().retrieve("nada") is None

    def test_delete_existing_key(self) -> None:
        """Apagar o que existe devolve verdadeiro e a chave passa a ler nulo."""
        # Given
        storage = KeychainStorage()
        storage.save("v", "chave")

        # When
        deleted = storage.delete("chave")

        # Then
        assert deleted is True
        assert storage.retrieve("chave") is None

    def test_delete_missing_key(self) -> None:
        """Apagar o que não existe devolve falso."""
        # When / Then
        assert KeychainStorage().delete("nada") is False

    def test_clean_all_keeps_the_secrets(self) -> None:
        """Limpar tudo não faz nada no cofre."""
        # Given
        storage = KeychainStorage()
        storage.save("v", "chave")

        # When
        storage.clean_all()

        # Then
        assert storage.retrieve("chave") == "v"


class BackendDouble:
    """Dublê de um cofre do sistema: só existe para ser entregue ao `keyring.set_keyring`."""


class TestKeychainStoragePlatformChoice:
    @pytest.fixture
    def installed(self, monkeypatch: pytest.MonkeyPatch) -> list[object]:
        chosen: list[object] = []
        monkeypatch.setattr(keyring, "set_keyring", chosen.append)
        for module, name in [
            ("keyring.backends.Windows", "WinVaultKeyring"),
            ("keyring.backends.macOS", "Keyring"),
            ("keyring.backends.SecretService", "Keyring"),
        ]:
            double = types.ModuleType(module)
            setattr(double, name, type(f"{module}.{name}", (BackendDouble,), {}))
            monkeypatch.setitem(sys.modules, module, double)
        return chosen

    @pytest.mark.parametrize(("platform", "module"), [
        ("win32", "keyring.backends.Windows"),
        ("darwin", "keyring.backends.macOS"),
        ("linux", "keyring.backends.SecretService"),
    ])
    def test_production_installs_the_system_keyring(
        self, monkeypatch: pytest.MonkeyPatch, installed: list[object], platform: str, module: str
    ) -> None:
        """Em produção o cofre instalado é o do sistema e nunca o em memória."""
        # Given
        monkeypatch.setattr(_keychain, "ENVIRONMENT", AppEnvironment.PROD)

        # When
        with monkeypatch.context() as scoped:
            scoped.setattr(sys, "platform", platform)
            KeychainStorage()

        # Then
        assert len(installed) == 1
        assert type(installed[0]).__name__.startswith(module)
        assert installed[0] is not memory_keyring

    @pytest.mark.parametrize("platform", ["win32", "darwin", "linux"])
    def test_test_environment_installs_only_the_memory_keyring(
        self, monkeypatch: pytest.MonkeyPatch, installed: list[object], platform: str
    ) -> None:
        """Em teste só o cofre em memória é instalado, em qualquer sistema."""
        # Given
        monkeypatch.setattr(_keychain, "ENVIRONMENT", AppEnvironment.TEST)

        # When
        with monkeypatch.context() as scoped:
            scoped.setattr(sys, "platform", platform)
            KeychainStorage()

        # Then
        assert installed == [memory_keyring]
