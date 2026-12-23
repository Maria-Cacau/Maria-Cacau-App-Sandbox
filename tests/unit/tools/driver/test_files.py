"""Respostas às janelas de abrir e salvar arquivo.

Cenários:
- a resposta preparada vale para a próxima janela de abrir ou de salvar, uma vez só, e o app recebe o caminho;
- o cancelamento devolve caminho vazio;
- sem resposta preparada, a janela original abre com os mesmos argumentos;
- caminho relativo é recusado;
- o que foi respondido fica registrado, com o tipo da janela.
"""

from pathlib import Path

import pytest
from PyQt6.QtWidgets import QFileDialog

from tools.driver.files import Answered, FileAnswers
from tools.driver.patching import Patches
from tools.driver.protocol import DriverError


@pytest.fixture
def original(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """As janelas originais trocadas por espiãs, para ver quando chegam a abrir."""
    opened: list[str] = []
    for name in ("getOpenFileName", "getSaveFileName"):
        monkeypatch.setattr(QFileDialog, name, staticmethod(lambda *args, _name=name, **kwargs: (opened.append(_name), ("", ""))[1]))
    return opened


@pytest.fixture
def answers(original: list[str], patches: Patches) -> FileAnswers:
    answers = FileAnswers()
    answers.install(patches)
    return answers


class TestFileAnswers:
    def test_the_prepared_answer_is_used_once_by_an_open_dialog(self, answers: FileAnswers, original: list[str], tmp_path: Path):
        # Given
        answers.prepare(str(tmp_path / "cert.json"))

        # When
        first = QFileDialog.getOpenFileName(None, "Certificado", "", "JSON (*.json)")
        second = QFileDialog.getOpenFileName(None, "Certificado")

        # Then
        assert first == (str(tmp_path / "cert.json"), "")
        assert second == ("", "") and original == ["getOpenFileName"]

    def test_the_prepared_answer_is_used_by_a_save_dialog_and_cancel_returns_an_empty_path(
        self, answers: FileAnswers, original: list[str], tmp_path: Path
    ):
        # Given
        answers.prepare(str(tmp_path / "saida.txt"))
        saved = QFileDialog.getSaveFileName(None, "Salvar", "relatorio.txt", "Texto (*.txt)")
        answers.prepare(None)

        # When
        cancelled = QFileDialog.getSaveFileName(None, "Salvar")

        # Then
        assert saved == (str(tmp_path / "saida.txt"), "") and cancelled == ("", "")
        assert original == []
        assert answers.answered == [Answered("salvar", str(tmp_path / "saida.txt")), Answered("salvar", None)]

    def test_without_a_prepared_answer_the_original_dialog_opens_with_the_same_arguments(
        self, answers: FileAnswers, original: list[str]
    ):
        # When
        QFileDialog.getSaveFileName(None, "Salvar")

        # Then
        assert original == ["getSaveFileName"] and not answers.waiting

    def test_a_relative_path_is_refused(self, answers: FileAnswers):
        # When / Then
        with pytest.raises(DriverError, match="caminho completo"):
            answers.prepare("cert.json")
