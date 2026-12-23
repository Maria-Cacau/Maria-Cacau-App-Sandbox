"""Respostas às janelas de abrir e salvar arquivo do sistema, para o app seguir sem ninguém escolher o arquivo."""

from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtWidgets import QFileDialog

from .patching import Patches
from .protocol import DriverError

_KINDS = {"getOpenFileName": "abrir", "getSaveFileName": "salvar"}


@dataclass(frozen=True)
class Answered:
    kind: str
    path: str | None


class FileAnswers:
    """Guarda uma resposta para a próxima janela de abrir ou salvar e a entrega uma vez só; sem resposta
    preparada, a janela original abre. O código do app que lê ou grava o arquivo roda normalmente."""

    def __init__(self) -> None:
        self._pending: Answered | None = None
        self.answered: list[Answered] = []

    def prepare(self, path: str | None) -> None:
        """Prepara o caminho, ou o cancelamento (`None`), para a próxima janela."""
        if path is not None and not Path(path).is_absolute():
            raise DriverError(f"Use o caminho completo do arquivo, não {path!r}.")
        self._pending = Answered("", path)

    @property
    def waiting(self) -> bool:
        return self._pending is not None

    def install(self, patches: Patches) -> None:
        for name in _KINDS:
            patches.set(QFileDialog, name, staticmethod(self._replacement(name, getattr(QFileDialog, name))))

    def _replacement(self, name: str, original):
        def answer(*args, **kwargs):
            if self._pending is None:
                return original(*args, **kwargs)
            chosen, self._pending = self._pending.path, None
            self.answered.append(Answered(_KINDS[name], chosen))
            return (chosen or "", "")

        return answer
