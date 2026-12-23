"""`DeliveryController.handle_report_generated`: registro da consulta e cronômetro.

Cenários:
- resposta depois de uma consulta pedida: o log leva a duração e o cronômetro zera;
- segunda resposta sem nova consulta (cronômetro vazio): não levanta e a duração fica vazia.

Fora deste arquivo: o texto do relatório (casos de uso) e a tela (testes de tela).
"""

from types import SimpleNamespace

import pytest

from maria_cacau.features.home.sub_features.delivery.presentation import (
    controller as controller_module,
)
from maria_cacau.features.home.sub_features.delivery.presentation.controller import (
    DeliveryController,
)
from tests.mocks.observability import LogSpy, spy_log


class _View:
    def update_data(self, data: object) -> None:
        pass


@pytest.fixture
def log(monkeypatch: pytest.MonkeyPatch) -> LogSpy:
    return spy_log(monkeypatch)


def _controller(start_time: float | None) -> DeliveryController:
    controller = object.__new__(DeliveryController)
    controller.view = _View()
    controller._summary = None
    controller._start_time = start_time
    return controller


_DATA = SimpleNamespace(start="01/01/2026", end="02/01/2026", date="01/01/2026")


class TestDeliveryControllerQueryLog:
    def test_response_logs_the_duration_and_resets_the_timer(
        self, log: LogSpy, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Com a consulta pedida às 10.0 e a resposta às 12.34, a duração é 2.3 s."""
        # Given
        monkeypatch.setattr(controller_module.time, "time", lambda: 12.34)
        controller = _controller(10.0)

        # When
        controller.handle_report_generated(_DATA)

        # Then
        assert log.calls[0][1]["duration_s"] == 2.3
        assert controller._start_time is None

    def test_second_response_without_a_new_query_does_not_raise(self, log: LogSpy) -> None:
        """Sem cronômetro (resposta repetida), o resumo é atualizado e a duração fica vazia."""
        # Given
        controller = _controller(None)

        # When
        controller.handle_report_generated(_DATA)

        # Then
        assert controller._summary is _DATA
        assert log.calls[0][1]["duration_s"] is None
