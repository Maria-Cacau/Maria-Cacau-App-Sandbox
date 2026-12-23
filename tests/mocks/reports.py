"""Dublês das frentes de produtos e entregas: client HTTP, planilha, repositórios e eventos de requisição."""

import json
from collections.abc import Callable

from PyQt6.QtWidgets import QWidget

from maria_cacau.core.bus import bus
from maria_cacau.core.network import HTTPRequest, HTTPResponse
from maria_cacau.features.home.sub_features.delivery.data.repository import (
    OrdersRepository,
)
from maria_cacau.features.home.sub_features.delivery.domain.models import (
    DeliveriesSummary,
    PendentRowModel,
)
from maria_cacau.features.home.sub_features.summary.data.repository import (
    SummaryRepository,
)
from maria_cacau.features.home.sub_features.summary.domain.models import OrderModel


def json_response(payload: object, status: int = 200) -> HTTPResponse:
    """Mock: resposta HTTP com o corpo em JSON."""
    return HTTPResponse(status_code=status, headers={}, body=json.dumps(payload).encode())


def raw_response(body: bytes, status: int) -> HTTPResponse:
    """Mock: resposta HTTP com corpo que pode não ser JSON."""
    return HTTPResponse(status_code=status, headers={}, body=body)


class MockHTTPClient:
    """Mock: client HTTP que devolve a resposta dada, guarda as requisições e registra a chamada em `events`."""

    def __init__(self, response: HTTPResponse, events: list[tuple[str, object]] | None = None) -> None:
        self.response = response
        self.requests: list[HTTPRequest] = []
        self._events = events

    def execute(self, request: HTTPRequest) -> HTTPResponse:
        self.requests.append(request)
        if self._events is not None:
            self._events.append(("call", request.path))
        return self.response


class RequestSignals:
    """Spy: escuta `request_started` e `request_finished` e guarda a ordem em `events`."""

    def __init__(self) -> None:
        self.events: list[tuple[str, object]] = []
        self._on_started = lambda service: self.events.append(("started", service))
        self._on_finished = lambda service: self.events.append(("finished", service))
        bus.request_started.connect(self._on_started)
        bus.request_finished.connect(self._on_finished)

    def close(self) -> None:
        bus.request_started.disconnect(self._on_started)
        bus.request_finished.disconnect(self._on_finished)


class MockDataSource:
    """Mock: planilha que devolve as linhas dadas e guarda os argumentos de cada busca."""

    def __init__(self, rows: list[dict] | None = None, by_number: dict | None = None) -> None:
        self.rows = rows or []
        self.by_number = by_number
        self.calls: list[tuple] = []

    def fetch_orders_by_period(self, start: str, end: str) -> list[dict]:
        self.calls.append(("period", start, end))
        return self.rows

    def fetch_orders_by_date(self, date: str) -> list[dict]:
        self.calls.append(("date", date))
        return self.rows

    def fetch_order_by_number(self, number: str) -> dict | None:
        self.calls.append(("number", number))
        return self.by_number


class SpyReportView(QWidget):
    """Spy: tela de relatório que conta as vezes que foi limpa e reativada."""

    def __init__(self) -> None:
        super().__init__()
        self.cleared = 0
        self.activated = 0

    def clear_content(self) -> None:
        self.cleared += 1

    def activate_button_state(self) -> None:
        self.activated += 1


class SpySummaryRepository(SummaryRepository):
    """Spy: repositório do resumo que devolve os pedidos dados e guarda o período pedido."""

    def __init__(self, orders: list[OrderModel]) -> None:
        self.orders = orders
        self.periods: list[tuple[str, str]] = []

    def get_by_period(self, start: str, end: str) -> list[OrderModel]:
        self.periods.append((start, end))
        return self.orders


class SpyDeliveryRepository(OrdersRepository):
    """Spy: repositório de entregas que devolve o que foi dado e guarda a data de cada chamada."""

    def __init__(self, deliveries: DeliveriesSummary, pendent: list[PendentRowModel]) -> None:
        self.deliveries = deliveries
        self.pendent = pendent
        self.dates: list[tuple[str, str]] = []

    def get_deliveries(self, date: str) -> DeliveriesSummary:
        self.dates.append(("deliveries", date))
        return self.deliveries

    def get_pendent_payments(self, date: str) -> list[PendentRowModel]:
        self.dates.append(("payments", date))
        return self.pendent


def failing(error: Exception) -> Callable[..., None]:
    """Mock: função que levanta `error` em qualquer chamada."""

    def raise_error(*args: object, **kwargs: object) -> None:
        raise error

    return raise_error
