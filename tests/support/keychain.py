"""Trava do cofre do sistema: nenhum teste alcança o Keychain, o Credential Manager ou o Secret Service.

Vale desde o import do app, porque os storages escolhem o cofre ao serem criados, e vale mesmo se o
app escolher o cofre de produção por engano."""

import os

import keyring
from keyring.backend import KeyringBackend

_SYSTEM_BACKENDS = "keyring.backends."


class SystemKeychainBlocked(BaseException):
    """Fora de `Exception` para o app não conseguir capturar: a execução para na hora."""


def block_system_keychain() -> None:
    os.environ["PYTHON_KEYRING_BACKEND"] = "keyring.backends.fail.Keyring"
    original = keyring.set_keyring

    def refuse_system(backend: KeyringBackend) -> None:
        if type(backend).__module__.startswith(_SYSTEM_BACKENDS):
            raise SystemKeychainBlocked(f"Cofre do sistema bloqueado no teste: {type(backend)!r}")
        original(backend)

    keyring.set_keyring = refuse_system
