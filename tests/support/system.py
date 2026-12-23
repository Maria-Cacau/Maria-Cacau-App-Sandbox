"""Fronteiras do sistema operacional que o teste controla: área de transferência, janelas de
arquivos e navegador. Só a resposta da janela e a abertura do navegador são simuladas; o código do app
que lê ou grava o arquivo roda de verdade."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QApplication, QFileDialog


@pytest.fixture
def clipboard() -> Iterator[QApplication]:
    """Devolve a área de transferência ao que havia antes do teste."""
    board = QApplication.clipboard()
    previous = board.text()
    yield board
    board.setText(previous)


class SaveDialog:
    def __init__(self) -> None:
        self.answer = ""

    def choose(self, path: Path) -> None:
        self.answer = str(path)

    def cancel(self) -> None:
        self.answer = ""


@pytest.fixture
def save_dialog(monkeypatch: pytest.MonkeyPatch) -> SaveDialog:
    dialog = SaveDialog()
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", lambda *args, **kwargs: (dialog.answer, "")
    )
    return dialog


class OpenDialog:
    def __init__(self) -> None:
        self.answer = ""

    def choose(self, path: Path) -> None:
        self.answer = str(path)

    def cancel(self) -> None:
        self.answer = ""


@pytest.fixture
def open_dialog(monkeypatch: pytest.MonkeyPatch) -> OpenDialog:
    dialog = OpenDialog()
    monkeypatch.setattr(
        QFileDialog, "getOpenFileName", lambda *args, **kwargs: (dialog.answer, "")
    )
    return dialog


class Browser:
    def __init__(self) -> None:
        self.opened: list[str] = []

    def open(self, url: QUrl) -> bool:
        self.opened.append(url.toString())
        return True


@pytest.fixture
def browser(monkeypatch: pytest.MonkeyPatch) -> Browser:
    fake = Browser()
    monkeypatch.setattr(QDesktopServices, "openUrl", fake.open)
    return fake
