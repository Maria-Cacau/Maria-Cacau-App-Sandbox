"""Comportamento compartilhado pelas telas de relatório (copiar, salvar, limpar, erro)."""

from enum import Enum
from typing import Protocol

from mc_designsystem.components import DSDialog
from PyQt6.QtWidgets import QApplication, QWidget

from maria_cacau.assets import strings
from maria_cacau.core.error import ErrorModel, unexpected_error
from maria_cacau.core.helpers import save_text_file
from maria_cacau.core.observability import observability


class _ReportResult(Protocol):
    report: str


class _ReportView(Protocol):
    def clear_content(self) -> None: ...

    def activate_button_state(self) -> None: ...


class ReportControllerMixin:
    """Ações de relatório dos controllers.

    O controller fornece `view` (QWidget que satisfaz `_ReportView`), `_summary`, os eventos
    de observabilidade e `_default_file_name`.
    """

    view: QWidget | _ReportView
    _summary: _ReportResult | None
    _copy_event: Enum
    _save_event: Enum
    _error_event: Enum

    def _default_file_name(self, summary: _ReportResult) -> str:
        raise NotImplementedError

    def on_clear_report(self) -> None:
        self._summary = None
        self.view.clear_content()

    def on_copy_report(self) -> None:
        QApplication.clipboard().setText(self._summary.report)
        observability.log(self._copy_event)

    def on_save_report(self) -> None:
        try:
            saved = save_text_file(
                self.view,
                strings.SAVE_REPORT_TITLE,
                self._default_file_name(self._summary),
                strings.SAVE_REPORT_FILTER,
                self._summary.report,
            )
        except OSError as e:
            DSDialog.message(self.view, unexpected_error(e).to_popup())
            return
        if saved:
            observability.log(self._save_event)

    def handle_error(self, error: ErrorModel) -> None:
        observability.log(self._error_event, code=error.code)
        DSDialog.message(self.view, error.to_popup())
        self.view.activate_button_state()
