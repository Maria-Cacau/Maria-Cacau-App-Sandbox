"""Estado global do app zerado e devolvido: pasta de dados, cofre, índices dos storages, sessão,
clientes de rede e, no pacote do backend, ambiente, observador, planilha, credencial da Meta e dublês.

Os índices são rastreados na criação (custa nada por teste); varrer o heap com `gc` a cada teste
custa ~7 ms, o que dobraria o tempo dos testes unitários.

Não cobre `os.environ`: quem altera variável de ambiente usa `monkeypatch`."""

import gc
import weakref
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from maria_cacau_backend import Environment
from maria_cacau_backend._runtime import runtime
from maria_cacau_backend.data_source import data_source
from maria_cacau_backend.features.meta import meta_session
from maria_cacau_backend.testing import reset_faults, reset_meta_post

from maria_cacau.core.environment import DATA_DIR
from maria_cacau.core.network import _config as network
from maria_cacau.core.observability import observability
from maria_cacau.core.session import AppSession, session
from maria_cacau.core.storage._index import StorageIndex
from maria_cacau.testing import memory_keyring

_KEPT_FILES = {"logs.log"}
_DATA_SOURCE_FIELDS = ("_client", "_sheet_id", "_vm")

_indexes: "weakref.WeakSet[StorageIndex]" = weakref.WeakSet(
    obj for obj in gc.get_objects() if isinstance(obj, StorageIndex)
)
_original_init = StorageIndex.__init__


def _tracked_init(self: StorageIndex, *args: object, **kwargs: object) -> None:
    _original_init(self, *args, **kwargs)
    _indexes.add(self)


StorageIndex.__init__ = _tracked_init


def _data_files() -> dict[Path, bytes]:
    return {
        path: path.read_bytes()
        for path in DATA_DIR.rglob("*")
        if path.is_file() and path.name not in _KEPT_FILES
    }


def _replace_data_files(files: dict[Path, bytes]) -> None:
    for path in _data_files():
        path.unlink()
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


def _data_source_state() -> dict[str, object]:
    return {name: getattr(data_source, name) for name in _DATA_SOURCE_FIELDS}


@contextmanager
def isolated_state() -> Iterator[None]:
    """Dentro do bloco tudo começa vazio; ao sair, o que existia antes volta. Índices criados dentro
    do bloco são relidos da pasta restaurada."""
    files = _data_files()
    keys = dict(memory_keyring._store)
    indexes = [(index, dict(index._data)) for index in list(_indexes)]
    saved_session = dict(vars(session))
    saved_override = network._override_client
    saved_active = network._active_client
    saved_source = _data_source_state()
    saved_meta = meta_session.current()
    saved_runtime = (runtime.environment, runtime.observer)

    _replace_data_files({})
    memory_keyring._store.clear()
    for index, _ in indexes:
        index._data.clear()
    vars(session).update(vars(AppSession()))
    network._override_client = None
    network._active_client = None
    vars(data_source).update(dict.fromkeys(_DATA_SOURCE_FIELDS))
    meta_session.clear()
    runtime.configure(Environment.TEST, observability)
    reset_faults()
    reset_meta_post()
    try:
        yield
    finally:
        reset_faults()
        reset_meta_post()
        vars(data_source).update(saved_source)
        meta_session.clear()
        if saved_meta is not None:
            meta_session.set(saved_meta)
        runtime.configure(*saved_runtime)
        network._active_client = saved_active
        network._override_client = saved_override
        _replace_data_files(files)
        memory_keyring._store.clear()
        memory_keyring._store.update(keys)
        known = {id(index) for index, _ in indexes}
        for index, data in indexes:
            index._data.clear()
            index._data.update(data)
        for index in list(_indexes):
            if id(index) not in known:
                index._data.clear()
                index._data.update(index._load())
        vars(session).update(saved_session)
