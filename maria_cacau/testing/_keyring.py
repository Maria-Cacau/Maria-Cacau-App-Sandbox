"""Keyring em memória: o ambiente de teste nunca toca no cofre do sistema."""

from keyring.backend import KeyringBackend
from keyring.errors import PasswordDeleteError


class MemoryKeyring(KeyringBackend):
    """O `KeychainStorage` é instanciado mais de uma vez; por isso todas as instâncias de storage
    enxergam o mesmo dado por meio de `memory_keyring`, a instância única do módulo."""

    priority = 1

    def __init__(self) -> None:
        super().__init__()
        self._store: dict[tuple[str, str], str] = {}

    def get_password(self, service: str, username: str) -> str | None:
        return self._store.get((service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        self._store[(service, username)] = password

    def delete_password(self, service: str, username: str) -> None:
        try:
            del self._store[(service, username)]
        except KeyError:
            raise PasswordDeleteError("Password not found") from None


memory_keyring = MemoryKeyring()
