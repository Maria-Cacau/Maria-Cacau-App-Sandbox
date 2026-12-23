"""Espera do app assentar depois de uma ação: pedidos terminados e eventos processados, ou diálogo novo."""

import time
from collections.abc import Callable
from dataclasses import dataclass

from PyQt6.QtCore import QObject, QTimer
from PyQt6.QtWidgets import QWidget

QUIET_SECONDS = 0.1
POLL_MS = 10
DEFAULT_TIMEOUT = 10.0


class RequestTracker:
    """Conta os pedidos em andamento a partir dos signals de início e fim do barramento do app e
    guarda quando houve a última atividade."""

    def __init__(self, started, finished, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self.pending = 0
        self.last_activity = clock()
        started.connect(self._on_started)
        finished.connect(self._on_finished)

    def _on_started(self, _service: object) -> None:
        self.pending += 1
        self.last_activity = self._clock()

    def _on_finished(self, _service: object) -> None:
        self.pending = max(0, self.pending - 1)
        self.last_activity = self._clock()


@dataclass(frozen=True)
class Outcome:
    settled: bool
    pending: int
    dialog: str | None


class Settler(QObject):
    """Sonda o app até ele assentar, sem bloquear o loop de eventos: o loop segue processando os
    eventos (e o `exec()` aninhado de um diálogo) enquanto a espera corre em timer.

    Assentou quando não há pedido em andamento e nada aconteceu por `QUIET_SECONDS`; o tempo quieto
    cobre o intervalo entre o clique e o início do pedido na thread de trabalho, e a entrega do
    resultado à thread principal. Um diálogo modal que não estava aberto antes assenta na hora, pois
    o `exec()` dele só volta quando o usuário responde."""

    def __init__(
        self,
        tracker: RequestTracker,
        modal_dialog: Callable[[], QWidget | None],
        title: Callable[[QWidget], str],
        clock: Callable[[], float] = time.monotonic,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._tracker = tracker
        self._modal_dialog = modal_dialog
        self._title = title
        self._clock = clock

    def wait(self, timeout: float, done: Callable[[Outcome], None], previous: QWidget | None = None) -> None:
        started = self._clock()
        timer = QTimer(self)
        timer.setInterval(POLL_MS)

        def finish(settled: bool, dialog: QWidget | None) -> None:
            timer.stop()
            timer.deleteLater()
            title = self._title(dialog) if dialog is not None else None
            done(Outcome(settled, self._tracker.pending, title))

        def poll() -> None:
            now = self._clock()
            dialog = self._modal_dialog()
            opened = dialog is not None and dialog is not previous and dialog.isVisible()
            quiet = self._tracker.pending == 0 and now - max(self._tracker.last_activity, started) >= QUIET_SECONDS
            if opened or quiet:
                finish(True, dialog)
            elif now - started >= timeout:
                finish(False, dialog)

        timer.timeout.connect(poll)
        timer.start()
