"""Índice de chave → destino do `SecurityStorage`.

É dica, não verdade: se sumir (máquina nova, arquivo corrompido, um `clean_all` de outro
storage), o `retrieve` ainda encontra o dado procurando nos dois destinos — não trava a
aplicação. Carregado na inicialização e mantido em memória; a escrita usa lock porque o app
consulta o storage a partir de `ThreadPoolExecutor` nos ViewModels (mesmo precedente do
`threading.Lock()` em `GoogleSheetsDataSource`).

Sem extensão `.json` de propósito: o `CacheStorage.clean_all()` faz `glob('*.json')` na mesma
pasta (`~/.mariacacau`), e um `storage-index.json` seria apagado junto com o cache.
"""

import json
import threading
from pathlib import Path

from ..environment import DATA_DIR
from ._location import StorageLocation

_INDEX_PATH = DATA_DIR / 'storage-index'


def _to_location(value: str | None) -> StorageLocation | None:
    """Destino desconhecido (índice de outra versão ou editado à mão) vale como ausente."""
    try:
        return StorageLocation(value)
    except ValueError:
        return None


class StorageIndex:
    def __init__(self, path: Path = _INDEX_PATH) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._data: dict[str, str] = self._load()

    def get(self, key: str) -> StorageLocation | None:
        with self._lock:
            value = self._data.get(key)
        return _to_location(value)

    def set(self, key: str, location: StorageLocation) -> None:
        with self._lock:
            self._data[key] = location.value
            self._save()

    def delete(self, key: str) -> None:
        with self._lock:
            self._data.pop(key, None)
            self._save()

    def clear(self) -> None:
        with self._lock:
            self._data.clear()
            self._save()

    def items(self) -> list[tuple[str, StorageLocation]]:
        with self._lock:
            pairs = [(key, _to_location(value)) for key, value in self._data.items()]
        return [(key, location) for key, location in pairs if location is not None]

    def _load(self) -> dict[str, str]:
        if not self._path.exists():
            return {}
        try:
            data = json.loads(self._path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(
            json.dumps(self._data, ensure_ascii=False, indent=2),
            encoding='utf-8',
        )
