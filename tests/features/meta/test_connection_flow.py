"""Fluxo da conexão com a Meta: a credencial enviada por `PUT /meta` é a que o envio de conversão usa.

Cenários:
- sem sessão: `PUT /orders/<n>/conversion` responde 503 `MT01`, sem ler a planilha e sem chamar a Meta;
- depois do `PUT /meta`: o envio responde 204, a Meta (dublê) recebe o evento e a planilha ganha `Enviado`;
- com `test_event_code` na conexão: a planilha ganha `Teste`;
- token e dataset do `PUT /meta` chegam à chamada da Meta; um novo `PUT /meta` vale já no envio seguinte;
- depois do `DELETE /meta`: o envio volta a responder 503 `MT01`.

Fora deste arquivo: validação do corpo do `PUT /meta` (`test_route.py`) e a regra do envio em si
(`orders/subfeatures/conversion/test_service.py`).
"""

from collections.abc import Callable
from datetime import UTC, datetime

import pytest

from maria_cacau_backend import (
    Environment,
    HTTPMethod,
    HTTPRequest,
    HTTPResponse,
    testing,
)
from maria_cacau_backend._server import BackendServer
from maria_cacau_backend.data_source import PaymentCols, SheetCols
from maria_cacau_backend.features.orders import route as orders_route
from maria_cacau_backend.features.orders.subfeatures.conversion import (
    repository as repository_module,
)
from maria_cacau_backend.features.orders.subfeatures.conversion import (
    service as service_module,
)
from maria_cacau_backend.features.orders.subfeatures.conversion import validation
from maria_cacau_backend.features.orders.subfeatures.conversion.meta import payload
from tests.mocks.clock import frozen_datetime
from tests.mocks.meta import PostSpy, SheetSpy
from tests.mocks.network import DataSourceStub

NUMBER = "26512,1"
NOW = datetime(2026, 12, 13, 15, 0, tzinfo=UTC)
ORDER = {
    SheetCols.ORDER: NUMBER,
    SheetCols.CUSTOMER_NAME: "Maria Silva",
    SheetCols.CUSTOMER_PHONE: "11 90000-0001",
    SheetCols.CUSTOMER_EMAIL: "cliente@example.com",
    SheetCols.TOTAL: "25,00",
    PaymentCols.DATE.slot(1): "13/12/2026",
}


def connect(
    token: str, dataset_id: str, test_event_code: str | None = None
) -> HTTPResponse:
    settings = {"dataset_id": dataset_id}
    if test_event_code is not None:
        settings["test_event_code"] = test_event_code
    return BackendServer(Environment.TEST).execute(
        HTTPRequest(
            path="/meta",
            method=HTTPMethod.PUT,
            body={"access_token": token, "settings": settings},
        )
    )


def disconnect() -> HTTPResponse:
    return BackendServer(Environment.TEST).execute(
        HTTPRequest(path="/meta", method=HTTPMethod.DELETE)
    )


def send_conversion() -> HTTPResponse:
    return BackendServer(Environment.TEST).execute(
        HTTPRequest(path=f"/orders/{NUMBER}/conversion", method=HTTPMethod.PUT)
    )


@pytest.fixture(autouse=True)
def shop_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    for module in (service_module, validation, payload):
        monkeypatch.setattr(module, "datetime", frozen_datetime(NOW))
    monkeypatch.setattr(orders_route, "data_source", DataSourceStub(ready=True))


@pytest.fixture
def sheet(monkeypatch: pytest.MonkeyPatch) -> SheetSpy:
    spy = SheetSpy({NUMBER: dict(ORDER)})
    monkeypatch.setattr(repository_module, "data_source", spy)
    return spy


class TestMetaConnectionFlowWithoutSession:
    def test_conversion_is_unavailable(
        self, sheet: SheetSpy, meta_events: Callable[[], list[dict]]
    ) -> None:
        """Sem `PUT /meta` o envio responde 503 `MT01` e não gasta leitura nem chamada."""
        # When
        response = send_conversion()

        # Then
        assert response.status_code == 503
        assert response.json()["code"] == "MT01"
        assert sheet.fetched == []
        assert meta_events() == []

    def test_conversion_is_unavailable_after_disconnect(
        self, sheet: SheetSpy, meta_events: Callable[[], list[dict]]
    ) -> None:
        """Depois do `DELETE /meta` a credencial anterior não vale mais."""
        # Given
        connect("token-1", "111")
        disconnect()

        # When
        response = send_conversion()

        # Then
        assert response.status_code == 503
        assert response.json()["code"] == "MT01"
        assert meta_events() == []
        assert sheet.updates == []


class TestMetaConnectionFlowWithSession:
    def test_conversion_reaches_meta_and_marks_sheet(
        self, sheet: SheetSpy, meta_events: Callable[[], list[dict]]
    ) -> None:
        """Conectado, o envio chega à Meta e a planilha ganha `Enviado` com a data da loja."""
        # Given
        connect("token-17", "9876543210")

        # When
        response = send_conversion()

        # Then
        assert (response.status_code, response.body) == (204, b"")
        [event] = meta_events()
        assert event["event_id"] == "26512-1"
        assert sheet.updates == [
            (NUMBER, {"meta status": "Enviado", "meta dt envio": "13/12/2026"})
        ]

    def test_test_event_code_from_connection_marks_test(self, sheet: SheetSpy) -> None:
        """O código de teste enviado na conexão leva a planilha a `Teste`."""
        # Given
        connect("token-17", "9876543210", "TEST42")

        # When
        send_conversion()

        # Then
        assert sheet.updates == [
            (NUMBER, {"meta status": "Teste", "meta dt envio": "13/12/2026"})
        ]

    def test_test_event_code_goes_to_meta(
        self, sheet: SheetSpy, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """O código de teste da conexão vai no corpo da chamada à Meta."""
        # Given
        post = PostSpy()
        monkeypatch.setattr(testing, "fake_meta_post", post)
        connect("token-17", "9876543210", "TEST42")

        # When
        send_conversion()

        # Then
        [(_, data, _)] = post.calls
        assert data["test_event_code"] == "TEST42"

    def test_replaced_session_takes_effect_on_next_send(
        self, sheet: SheetSpy, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Um segundo `PUT /meta` troca token e dataset já no envio seguinte."""
        # Given
        post = PostSpy()
        monkeypatch.setattr(testing, "fake_meta_post", post)
        connect("token-17", "111")
        send_conversion()

        # When
        connect("token-23", "222")
        send_conversion()

        # Then
        assert [(url, data["access_token"]) for url, data, _ in post.calls] == [
            ("https://graph.facebook.com/v26.0/111/events", "token-17"),
            ("https://graph.facebook.com/v26.0/222/events", "token-23"),
        ]
