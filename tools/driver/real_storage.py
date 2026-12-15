"""Armazenamento do modo real: o app lê a pasta real e grava só numa camada em memória.

Os três storages de arquivo do app e o chaveiro são trocados no nível da classe, então valem para toda
instância, inclusive as criadas no import. O token da Meta nunca é lido da pasta."""

import json

from maria_cacau.core.storage import CacheStorage, StorageKey
from maria_cacau.core.storage._file import FileStorage
from maria_cacau.core.storage._index import StorageIndex
from maria_cacau.core.storage._keychain import KeychainStorage

from .overlay import Overlay
from .patching import Patches

INDEX_NAME = "storage-index"
HIDDEN_FILES = (f"{StorageKey.META_ACCESS_TOKEN}.credential",)


def _no_keychain(self) -> None:
    raise OSError("O chaveiro do sistema fica desligado no modo de dados reais.")


def install(patches: Patches, overlay: Overlay) -> None:
    def file_save(self, data: str, key: str) -> None:
        overlay.write(self._path(key).name, data)

    def file_retrieve(self, key: str) -> str | None:
        return overlay.read(self._path(key).name)

    def file_delete(self, key: str) -> bool:
        return overlay.delete(self._path(key).name)

    def file_clean_all(self) -> None:
        for name in overlay.names(".credential"):
            overlay.delete(name)

    def cache_save(self, data, key: str) -> None:
        overlay.write(self._path(key).name, json.dumps(data, ensure_ascii=False, indent=2))

    def cache_retrieve(self, key: str):
        text = overlay.read(self._path(key).name)
        if text is None:
            return None
        try:
            return json.loads(text)
        except ValueError:
            return None

    def cache_clean_all(self) -> None:
        for name in overlay.names(".json"):
            overlay.delete(name)

    def index_load(self) -> dict[str, str]:
        text = overlay.read(INDEX_NAME)
        try:
            data = json.loads(text) if text is not None else {}
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    def index_save(self) -> None:
        overlay.write(INDEX_NAME, json.dumps(self._data, ensure_ascii=False, indent=2))

    for name, function in (("save", file_save), ("retrieve", file_retrieve), ("delete", file_delete), ("clean_all", file_clean_all)):
        patches.set(FileStorage, name, function)
    for name, function in (("save", cache_save), ("retrieve", cache_retrieve), ("delete", file_delete), ("clean_all", cache_clean_all)):
        patches.set(CacheStorage, name, function)
    patches.set(StorageIndex, "_load", index_load)
    patches.set(StorageIndex, "_save", index_save)
    patches.set(KeychainStorage, "__init__", _no_keychain)
