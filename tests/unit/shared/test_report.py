"""`ReportControllerMixin`: copiar, salvar, limpar e erro dos relatórios das telas.

Cenários:
- copiar: o texto vai para a área de transferência e só o evento de cópia é registrado;
- salvar: o texto vai para o arquivo escolhido e só o evento de gravação é registrado;
- salvar com destino cancelado: nada gravado, nenhum evento;
- salvar com erro de escrita: aviso ao usuário, nenhum evento;
- limpar: o resumo some e a tela é limpa;
- erro: o aviso é mostrado, o botão volta ao estado ativo e o evento de erro leva só o código.

Fora deste arquivo: o texto do relatório (casos de uso) e o diálogo real (testes de tela).
"""

from enum import Enum
from pathlib import Path
from types import SimpleNamespace

import pytest
from PyQt6.QtWidgets import QApplication, QFileDialog

from maria_cacau.core.error import ErrorModel
from maria_cacau.shared import report as report_module
from maria_cacau.shared.report import ReportControllerMixin
from tests.mocks.observability import LogSpy, spy_log
from tests.mocks.reports import SpyReportView
from tests.support.system import SaveDialog


class _Event(Enum):
    COPY = "copy"
    SAVE = "save"
    ERROR = "error"


class _Controller(ReportControllerMixin):
    _copy_event = _Event.COPY
    _save_event = _Event.SAVE
    _error_event = _Event.ERROR

    def __init__(self, view: SpyReportView, text: str) -> None:
        self.view = view
        self._summary = SimpleNamespace(report=text)

    def _default_file_name(self, summary: object) -> str:
        return "relatorio.txt"


class _Setup:
    def __init__(self, controller: _Controller, view: SpyReportView, spy: LogSpy, popups: list) -> None:
        self.controller = controller
        self.view = view
        self.spy = spy
        self.popups = popups

    @property
    def logged(self) -> list[Enum]:
        return self.spy.events


@pytest.fixture
def setup(qapp, monkeypatch: pytest.MonkeyPatch, clipboard: QApplication) -> _Setup:
    spy = spy_log(monkeypatch)
    popups: list = []
    monkeypatch.setattr(report_module.DSDialog, "message", lambda parent, model: popups.append(model))
    view = SpyReportView()
    return _Setup(_Controller(view, "Sem nenhuma pendência!"), view, spy, popups)


class TestReportControllerMixinCopy:
    def test_copy_puts_the_report_on_the_clipboard(self, setup: _Setup) -> None:
        """O texto copiado é o do relatório e só o evento de cópia é registrado."""
        # Given
        controller = setup.controller

        # When
        controller.on_copy_report()

        # Then
        assert QApplication.clipboard().text() == "Sem nenhuma pendência!"
        assert setup.logged == [_Event.COPY]

    def test_copy_uses_the_current_report(self, setup: _Setup) -> None:
        """Com outro relatório, o texto copiado é o outro."""
        # Given
        setup.controller._summary = SimpleNamespace(report="outro texto")

        # When
        setup.controller.on_copy_report()

        # Then
        assert QApplication.clipboard().text() == "outro texto"


class TestReportControllerMixinSave:
    def test_save_writes_the_report_to_the_chosen_file(
        self, setup: _Setup, save_dialog: SaveDialog, tmp_path: Path,
    ) -> None:
        """O arquivo tem o texto do relatório e só o evento de gravação é registrado."""
        # Given
        target = tmp_path / "relatorio.txt"
        save_dialog.choose(target)

        # When
        setup.controller.on_save_report()

        # Then
        assert target.read_text(encoding="utf-8") == "Sem nenhuma pendência!"
        assert setup.logged == [_Event.SAVE]
        assert setup.popups == []

    def test_dialog_suggests_the_name_of_the_controller_and_the_report_title(
        self, setup: _Setup, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """O diálogo abre com o título e o filtro do relatório e o nome sugerido pelo controller."""
        # Given
        received: list[tuple] = []

        def fake_dialog(*args: object) -> tuple[str, str]:
            received.append(args)
            return "", ""

        monkeypatch.setattr(QFileDialog, "getSaveFileName", fake_dialog)

        # When
        setup.controller.on_save_report()

        # Then
        assert received == [(setup.view, "Salvar resumo", "relatorio.txt", "Texto (*.txt)")]

    def test_cancelled_save_writes_and_logs_nothing(
        self, setup: _Setup, save_dialog: SaveDialog, tmp_path: Path,
    ) -> None:
        """Diálogo cancelado: sem arquivo, sem evento, sem aviso."""
        # Given
        save_dialog.cancel()

        # When
        setup.controller.on_save_report()

        # Then
        assert list(tmp_path.iterdir()) == []
        assert (setup.logged, setup.popups) == ([], [])

    def test_write_error_warns_the_user_and_logs_nothing(
        self, setup: _Setup, save_dialog: SaveDialog, tmp_path: Path,
    ) -> None:
        """Pasta inexistente: o usuário vê o erro inesperado e nenhum evento de gravação é registrado."""
        # Given
        save_dialog.choose(tmp_path / "nao-existe" / "relatorio.txt")

        # When
        setup.controller.on_save_report()

        # Then
        assert [p.title for p in setup.popups] == ["Erro E001"]
        assert setup.logged == []


class TestReportControllerMixinClearAndError:
    def test_clear_drops_the_summary_and_clears_the_view(self, setup: _Setup) -> None:
        """Limpar esquece o resumo e limpa a tela."""
        # Given
        controller = setup.controller

        # When
        controller.on_clear_report()

        # Then
        assert setup.controller._summary is None
        assert (setup.view.cleared, setup.view.activated) == (1, 0)

    def test_error_shows_the_popup_and_reactivates_the_button(self, setup: _Setup) -> None:
        """O aviso leva o código do erro e a tela volta a aceitar a consulta."""
        # Given
        error = ErrorModel(code="DS22", user_message="Nao achou.", dev_message="detalhe")

        # When
        setup.controller.handle_error(error)

        # Then
        assert [(p.title, p.message) for p in setup.popups] == [("Erro DS22", "Nao achou.")]
        assert (setup.view.activated, setup.view.cleared) == (1, 0)

    def test_error_logs_only_the_code(self, setup: _Setup) -> None:
        """O texto técnico pode trazer dado do cliente: o log leva só o código."""
        # Given
        error = ErrorModel(code="DS22", user_message="Nao achou.", dev_message="Pedido 91001,0 de Maria")

        # When
        setup.controller.handle_error(error)

        # Then
        assert setup.spy.calls == [(_Event.ERROR, {"code": "DS22"})]
