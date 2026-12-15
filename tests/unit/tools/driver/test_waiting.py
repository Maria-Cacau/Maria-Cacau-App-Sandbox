"""Espera do app assentar.

Cenários:
- o rastreador conta pedidos iniciados e terminados, sem ficar negativo, e anota a última atividade;
- sem pedido nenhum, assenta depois do tempo quieto;
- com pedido em andamento só assenta depois que ele termina e passa o tempo quieto;
- passado o limite, devolve `settled=False` com quantos pedidos faltam, sem travar;
- diálogo modal novo assenta na hora, mesmo com pedido em andamento, e o que já estava aberto não conta.
"""

import pytest
from PyQt6.QtWidgets import QWidget

from tests.mocks.driver import RequestSignals
from tools.driver import waiting
from tools.driver.waiting import Outcome, RequestTracker, Settler


@pytest.fixture
def signals() -> RequestSignals:
    return RequestSignals()


@pytest.fixture
def tracker(signals: RequestSignals) -> RequestTracker:
    return RequestTracker(signals.started, signals.finished)


class Dialogs:
    """Diálogo modal que o app mostra, quando mostra."""

    def __init__(self) -> None:
        self.current: QWidget | None = None

    def __call__(self) -> QWidget | None:
        return self.current


@pytest.fixture
def dialogs() -> Dialogs:
    return Dialogs()


@pytest.fixture
def settler(tracker: RequestTracker, dialogs: Dialogs, qtbot) -> Settler:
    return Settler(tracker, dialogs, lambda dialog: dialog.windowTitle())


class Collected:
    def __init__(self) -> None:
        self.outcome: Outcome | None = None

    def __call__(self, outcome: Outcome) -> None:
        self.outcome = outcome


class TestRequestTracker:
    def test_counts_pending_requests(self, signals: RequestSignals, tracker: RequestTracker):
        # Given
        before = tracker.last_activity

        # When
        signals.started.emit("a")
        signals.started.emit("b")
        signals.finished.emit("a")

        # Then
        assert tracker.pending == 1
        assert tracker.last_activity >= before

    def test_pending_never_goes_negative(self, signals: RequestSignals, tracker: RequestTracker):
        # When
        signals.finished.emit("a")

        # Then
        assert tracker.pending == 0


class TestSettler:
    def test_settles_when_quiet(self, settler: Settler, qtbot):
        # Given
        collected = Collected()

        # When
        settler.wait(2, collected)
        qtbot.waitUntil(lambda: collected.outcome is not None, timeout=2000)

        # Then
        assert collected.outcome == Outcome(True, 0, None)

    def test_waits_for_the_pending_request_to_finish(self, settler: Settler, signals: RequestSignals, qtbot):
        # Given
        collected = Collected()
        signals.started.emit("a")

        # When
        settler.wait(5, collected)
        qtbot.wait(int(waiting.QUIET_SECONDS * 1000) * 3)
        assert collected.outcome is None
        signals.finished.emit("a")
        qtbot.waitUntil(lambda: collected.outcome is not None, timeout=2000)

        # Then
        assert collected.outcome == Outcome(True, 0, None)

    def test_gives_up_at_the_limit_and_reports_what_is_pending(self, settler: Settler, signals: RequestSignals, qtbot):
        # Given
        collected = Collected()
        signals.started.emit("a")

        # When
        settler.wait(0.15, collected)
        qtbot.waitUntil(lambda: collected.outcome is not None, timeout=2000)

        # Then
        assert collected.outcome == Outcome(False, 1, None)

    def test_new_modal_dialog_settles_even_with_a_pending_request(
        self, settler: Settler, dialogs: Dialogs, signals: RequestSignals, qtbot
    ):
        # Given
        collected = Collected()
        signals.started.emit("a")
        dialog = QWidget()
        dialog.setWindowTitle("Aviso")
        qtbot.addWidget(dialog)
        dialog.show()

        # When
        settler.wait(5, collected)
        dialogs.current = dialog
        qtbot.waitUntil(lambda: collected.outcome is not None, timeout=2000)

        # Then
        assert collected.outcome == Outcome(True, 1, "Aviso")

    def test_dialog_already_open_does_not_settle_by_itself(
        self, settler: Settler, dialogs: Dialogs, signals: RequestSignals, qtbot
    ):
        # Given
        collected = Collected()
        dialog = QWidget()
        qtbot.addWidget(dialog)
        dialog.show()
        dialogs.current = dialog
        signals.started.emit("a")

        # When
        settler.wait(0.15, collected, previous=dialog)
        qtbot.waitUntil(lambda: collected.outcome is not None, timeout=2000)

        # Then
        assert collected.outcome.settled is False
