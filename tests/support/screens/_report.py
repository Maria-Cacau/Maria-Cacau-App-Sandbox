"""Base das telas de relatório (Produtos e Entregas): consultar, limpar, copiar e salvar."""

from enum import StrEnum
from typing import ClassVar

from mc_designsystem.components import DSEmptyState, DSLabel
from mc_designsystem.helpers import DSIdentifierPart, ds_part_name
from pytestqt.wait_signal import SignalBlocker

from ._screen import Screen

_QUERY_TIMEOUT_MS = 5_000


class ReportScreen(Screen):
    """A subclasse informa os identificadores da tela (`_ids`, com QUERY, CLEAR, COPY, SAVE e
    EMPTY_STATE) e os signals da feature (`_signals`, com `report_generated` e `error`)."""

    _ids: ClassVar[type[StrEnum]]
    _signals: ClassVar[object]

    def query(self) -> None:
        with self._qtbot.waitSignal(self._signals.report_generated, timeout=_QUERY_TIMEOUT_MS):
            self.click(self._ids.QUERY)

    def query_failing(self) -> None:
        with self._qtbot.waitSignal(self._signals.error, timeout=_QUERY_TIMEOUT_MS):
            self.click(self._ids.QUERY)

    def query_twice(self) -> None:
        with self._qtbot.waitSignal(self._signals.report_generated, timeout=_QUERY_TIMEOUT_MS):
            self.double_click(self._ids.QUERY)

    def begin_query(self, failing: bool = False) -> SignalBlocker:
        """Clica em Consultar sem esperar; `finish_query` espera o resultado (ou o erro, se `failing`)."""
        outcome = self._signals.error if failing else self._signals.report_generated
        pending = self._qtbot.waitSignal(outcome, timeout=_QUERY_TIMEOUT_MS)
        self.click(self._ids.QUERY)
        return pending

    def finish_query(self, pending: SignalBlocker) -> None:
        pending.wait()

    def clear(self) -> None:
        self.click(self._ids.CLEAR)

    def copy(self) -> None:
        self.click(self._ids.COPY)

    def save(self) -> None:
        self.click(self._ids.SAVE)

    @property
    def is_empty(self) -> bool:
        return self.find(DSEmptyState, self._ids.EMPTY_STATE).isVisible()

    def _stat_value(self, stat: StrEnum) -> str:
        return self.find(DSLabel, ds_part_name(stat, DSIdentifierPart.VALUE)).text()
