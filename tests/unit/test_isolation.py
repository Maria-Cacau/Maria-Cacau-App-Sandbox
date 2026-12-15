"""Prova do isolamento automático de `tests/support/isolation.py` e `tests/unit/conftest.py`.

Cada teste prova o seu ponto sozinho: a lógica de isolamento roda dentro do teste, sobre o estado
que ele mesmo escreveu antes, então a ordem dos testes não importa.

Cenários:
- rede: conectar e resolver nome falham na hora;
- cofre do sistema: escolher o do macOS, do Windows ou do Linux para a execução na hora;
- fixture automática: dois testes iguais sujam tudo, e o segundo só passa se a fixture limpou;
- limite de 5 s aplicado a este teste;
- falhas programadas da planilha e da Meta: descartadas ao entrar e ao sair;
- storage (global do repositório e aninhado na rota): dentro do isolamento não há cache, credencial,
  índice, sessão, clientes de rede nem planilha; ao sair, tudo volta como estava, inclusive o índice;
- índice criado dentro do bloco é relido da pasta restaurada ao sair.
"""

import socket
from collections.abc import Callable

import keyring
import pytest

from maria_cacau.backend.data_source import data_source
from maria_cacau.core.environment import DATA_DIR
from maria_cacau.core.network import _config as network
from maria_cacau.core.session import session
from maria_cacau.core.storage import (CacheStorage, SecurityStorage,
                                      StorageKey, StorageLocation)
from maria_cacau.core.storage._index import StorageIndex
from maria_cacau.features.auth.data import repository as auth_repository
from maria_cacau.testing import (fail_next_meta_post, fail_next_read,
                                 reset_faults, reset_meta_post)
from maria_cacau.testing._keyring import MemoryKeyring
from tests.support.isolation import isolated_state
from tests.support.keychain import SystemKeychainBlocked

KEY = StorageKey.GOOGLE_CREDENTIALS


def _module_storage() -> SecurityStorage:
    return auth_repository._security


def _nested_storage() -> SecurityStorage:
    from maria_cacau.backend.features.orders.subfeatures.conversion import \
        route
    return route._service._meta._security


class TestUnitIsolationNetwork:
    def test_connect_fails(self, guards: tuple[list[object], list[tuple[str, str]]]) -> None:
        """Conexão de saída é recusada; o registro da tentativa é consumido para o teste passar."""
        # Given
        connections, _ = guards

        # When / Then
        with pytest.raises(OSError, match="bloqueada"):
            socket.create_connection(("example.com", 80), timeout=1)
        assert connections
        connections.clear()

    def test_name_lookup_fails(self, guards: tuple[list[object], list[tuple[str, str]]]) -> None:
        """A resolução de nome também é recusada."""
        # Given
        connections, _ = guards

        # When / Then
        with pytest.raises(OSError, match="bloqueada"):
            socket.getaddrinfo("example.com", 443)
        assert connections
        connections.clear()


def _dirty(secure: SecurityStorage, client: object) -> None:
    secure.save("secret", KEY)
    CacheStorage(DATA_DIR).save({"a": 1}, StorageKey.SHEETS)
    session.is_authenticated = True
    network.override(client)
    network.configure(client)
    data_source._client = client
    data_source._sheet_id = "sheet"
    data_source._vm = client
    fail_next_read(RuntimeError("planilha"))
    fail_next_meta_post(RuntimeError("meta"))


def _snapshot(secure: SecurityStorage) -> tuple:
    return (
        secure._index.items(), secure.retrieve(KEY),
        CacheStorage(DATA_DIR).retrieve(StorageKey.SHEETS), session.is_authenticated,
        network._override_client, network._active_client,
        data_source._client, data_source._sheet_id, data_source._vm, data_source.is_ready(),
        reset_faults(), reset_meta_post(),
    )


CLEAN = ([], None, None, False, None, None, None, None, None, False, 0, 0)


class TestUnitIsolationKeychain:
    @pytest.mark.parametrize("system", ["macOS", "Windows", "SecretService"])
    def test_system_keychain_is_refused(self, system: str) -> None:
        """O app pode capturar `Exception`; a trava passa por cima dela, e o cofre em uso não muda."""
        # Given
        before = keyring.get_keyring()
        backend = type("Keyring", (MemoryKeyring,), {"__module__": f"keyring.backends.{system}"})()

        # When / Then
        with pytest.raises(SystemKeychainBlocked):
            keyring.set_keyring(backend)
        assert not issubclass(SystemKeychainBlocked, Exception)
        assert keyring.get_keyring() is before


class TestUnitIsolationFixture:
    @pytest.mark.parametrize("run", [1, 2])
    def test_every_test_starts_clean(self, run: int) -> None:
        """Os dois testes sujam tudo; o segundo só começa limpo se a fixture automática rodou."""
        # Given
        secure = _module_storage()

        # When
        found = _snapshot(secure)
        _dirty(secure, object())

        # Then
        assert found == CLEAN

    def test_unit_timeout_is_applied(self, request: pytest.FixtureRequest) -> None:
        """Todo teste unitário carrega o limite de 5 segundos."""
        # Given / When
        marker = request.node.get_closest_marker("timeout")

        # Then
        assert marker is not None
        assert marker.args == (5,)


@pytest.mark.parametrize("storage", [_module_storage, _nested_storage], ids=["module", "nested"])
class TestUnitIsolationStorage:
    def test_state_starts_empty(self, storage: Callable[[], SecurityStorage]) -> None:
        """O que foi escrito antes não aparece dentro do isolamento."""
        # Given
        secure = storage()
        _dirty(secure, object())

        # When
        with isolated_state():
            found = _snapshot(secure)

        # Then
        assert found == CLEAN

    def test_state_is_restored_on_exit(self, storage: Callable[[], SecurityStorage]) -> None:
        """Ao sair, volta tudo o que existia, índice incluso; o escrito dentro some e as falhas são descartadas."""
        # Given
        secure = storage()
        client = object()
        _dirty(secure, client)

        # When
        with isolated_state():
            secure.save("other", StorageKey.META_ACCESS_TOKEN)
            CacheStorage(DATA_DIR).save({"b": 2}, StorageKey.META_SETTINGS)
            session.is_authenticated = False
            network.override(object())
            network.configure(object())
            data_source._vm = None
            fail_next_read(RuntimeError("dentro"))
            fail_next_meta_post(RuntimeError("dentro"))

        # Then
        assert secure._index.items() == [(KEY, StorageLocation.KEYCHAIN)]
        assert secure.retrieve(KEY) == "secret"
        assert CacheStorage(DATA_DIR).retrieve(StorageKey.SHEETS) == {"a": 1}
        assert session.is_authenticated is True
        assert network._override_client is client
        assert network._active_client is client
        assert (data_source._client, data_source._sheet_id, data_source._vm) == (client, "sheet", client)
        assert secure.retrieve(StorageKey.META_ACCESS_TOKEN) is None
        assert CacheStorage(DATA_DIR).retrieve(StorageKey.META_SETTINGS) is None
        assert (reset_faults(), reset_meta_post()) == (0, 0)


class TestUnitIsolationIndexCreatedInside:
    def test_new_index_is_reloaded_from_restored_files(self) -> None:
        """Índice criado dentro do bloco não mantém na memória o que o bloco gravou."""
        # Given
        _module_storage().save("secret", KEY)

        # When
        with isolated_state():
            inside = StorageIndex()
            inside.set(StorageKey.META_ACCESS_TOKEN, StorageLocation.FILE)

        # Then
        assert inside.items() == [(KEY, StorageLocation.KEYCHAIN)]


class TestUnitIsolationFaults:
    def test_pending_faults_are_dropped_on_entry(self) -> None:
        """Falha programada e não consumida por um teste não chega ao seguinte."""
        # Given
        fail_next_read(RuntimeError("planilha"))
        fail_next_meta_post(RuntimeError("meta"))

        # When
        with isolated_state():
            left = (reset_faults(), reset_meta_post())

        # Then
        assert left == (0, 0)

    def test_faults_left_inside_are_dropped_on_exit(self) -> None:
        """Falha programada dentro do bloco e não consumida some ao sair dele."""
        # Given / When
        with isolated_state():
            fail_next_read(RuntimeError("planilha"))
            fail_next_meta_post(RuntimeError("meta"))

        # Then
        assert (reset_faults(), reset_meta_post()) == (0, 0)
