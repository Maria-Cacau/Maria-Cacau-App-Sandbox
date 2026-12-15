"""Camada de escrita por cima de uma pasta só de leitura (copy-on-write).

A leitura cai na pasta real quando a camada não tem o arquivo; escrita e remoção ficam só na memória do
processo, então nada vai ao disco nem à pasta real."""

import threading
from collections.abc import Iterable
from pathlib import Path


def _check(name: str) -> None:
    if name in ("", ".", "..") or Path(name).name != name:
        raise ValueError(f"Nome de arquivo inválido: {name!r}.")


class Overlay:
    """Arquivos de texto de uma pasta, com escrita e remoção só em memória. Os nomes em `hidden` nunca são lidos
    da pasta: valem como ausentes até alguém gravá-los por cima."""

    def __init__(self, base: Path, hidden: Iterable[str] = ()) -> None:
        self._base = base
        self._hidden = frozenset(hidden)
        self._written: dict[str, str] = {}
        self._deleted: set[str] = set()
        self._lock = threading.Lock()

    def read(self, name: str) -> str | None:
        _check(name)
        with self._lock:
            if name in self._written:
                return self._written[name]
            if name in self._deleted or name in self._hidden:
                return None
        try:
            return (self._base / name).read_text(encoding="utf-8")
        except OSError:
            return None

    def exists(self, name: str) -> bool:
        _check(name)
        with self._lock:
            if name in self._written:
                return True
            if name in self._deleted or name in self._hidden:
                return False
        return (self._base / name).is_file()

    def write(self, name: str, text: str) -> None:
        _check(name)
        with self._lock:
            self._written[name] = text
            self._deleted.discard(name)

    def delete(self, name: str) -> bool:
        """`True` se o arquivo existia, na camada ou na pasta."""
        existed = self.exists(name)
        with self._lock:
            self._written.pop(name, None)
            self._deleted.add(name)
        return existed

    def names(self, suffix: str) -> list[str]:
        """Nomes que terminam em `suffix`, vistos através da camada."""
        try:
            found = {path.name for path in self._base.glob(f"*{suffix}") if path.is_file()}
        except OSError:
            found = set()
        with self._lock:
            found |= {name for name in self._written if name.endswith(suffix)}
            return sorted(found - self._deleted - (self._hidden - self._written.keys()))
