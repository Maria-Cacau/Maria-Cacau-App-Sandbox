"""`ConversionService.send`: revalida, envia à Meta e grava o resultado na planilha.

Cenários:
- envio: a Meta recebe o evento do pedido e a planilha ganha `Enviado` com a data do dia da loja;
  em modo de teste ganha `Teste`; o comprovante (pedido, eventos recebidos, `fbtrace_id`, modo)
  é registrado;
- já `Enviado` (com espaços ao redor): sucesso sem falar com a Meta e sem gravar, mesmo que o
  pedido já não passasse na validação;
- credencial ausente: erro antes de ler a planilha; pedido inexistente: erro sem chamar a Meta;
- validação (ignorado, sem contato, sem data, vencido, total zerado): erro, Meta e planilha intactas;
- Meta indisponível (rede, 5xx, 429, limite): erro e nada gravado; credencial recusada (190, 102,
  10, 200-299): erro e nada gravado; evento recusado: grava `Negado` e levanta o erro;
- a planilha só é gravada depois que a Meta respondeu.

Fora deste arquivo: classificação de cada código de erro da Meta (meta/test_repository), conteúdo do
evento (meta/test_payload) e as regras isoladas da validação (test_validation).
"""

from collections.abc import Callable
from datetime import UTC, datetime

import pytest
import requests

from maria_cacau_backend.data_source import PaymentCols, SheetCols
from maria_cacau_backend.data_source.errors._errors import OrderNotFoundError
from maria_cacau_backend.features.meta import meta_session
from maria_cacau_backend.features.meta.session import MetaCredentials
from maria_cacau_backend.features.orders.subfeatures.conversion import (
    repository as repository_module,
)
from maria_cacau_backend.features.orders.subfeatures.conversion import (
    service as service_module,
)
from maria_cacau_backend.features.orders.subfeatures.conversion import validation
from maria_cacau_backend.features.orders.subfeatures.conversion.errors import (
    MetaAuthError,
    MetaNotConfiguredError,
    MetaRejectedError,
    MetaUnavailableError,
    NoContactError,
    NoPaymentDateError,
    OrderIgnoredError,
    OutsideWindowError,
    ZeroTotalError,
)
from maria_cacau_backend.features.orders.subfeatures.conversion.meta import payload
from maria_cacau_backend.features.orders.subfeatures.conversion.service import (
    ConversionService,
)
from maria_cacau_backend.testing import meta_error_response
from tests.mocks.clock import frozen_datetime
from tests.mocks.meta import SheetSpy
from tests.mocks.observer import ObserverSpy

NUMBER = "26512,1"
NOW = datetime(2026, 12, 13, 15, 0, tzinfo=UTC)


def order(**cells: str) -> dict[str, str]:
    return {
        SheetCols.ORDER: NUMBER,
        SheetCols.CUSTOMER_NAME: "Maria Silva",
        SheetCols.CUSTOMER_PHONE: "11 90000-0001",
        SheetCols.CUSTOMER_EMAIL: "cliente@example.com",
        SheetCols.TOTAL: "25,00",
        PaymentCols.DATE.slot(1): "13/12/2026",
        **cells,
    }


@pytest.fixture(autouse=True)
def shop_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    for module in (service_module, validation, payload):
        monkeypatch.setattr(module, "datetime", frozen_datetime(NOW))


@pytest.fixture
def sheet(monkeypatch: pytest.MonkeyPatch) -> SheetSpy:
    spy = SheetSpy({NUMBER: order()})
    monkeypatch.setattr(repository_module, "data_source", spy)
    return spy


@pytest.fixture
def configured() -> None:
    meta_session.set(MetaCredentials("fake-meta-token", "000000000000000"))


@pytest.fixture
def logged(observer: ObserverSpy) -> list[tuple[object, dict]]:
    return observer.calls


@pytest.mark.usefixtures("configured")
class TestConversionServiceSend:
    def test_sends_the_event_and_marks_the_sheet(
        self, sheet: SheetSpy, meta_events: Callable[[], list[dict]]
    ) -> None:
        """A Meta recebe o evento do pedido e a planilha ganha `Enviado` com a data da loja."""
        # Given
        service = ConversionService()

        # When
        service.send(NUMBER)

        # Then
        [event] = meta_events()
        assert event["event_name"] == "Purchase"
        assert event["event_id"] == "26512-1"
        assert sheet.updates == [
            (NUMBER, {"meta status": "Enviado", "meta dt envio": "13/12/2026"})
        ]

    def test_test_mode_marks_test(self, sheet: SheetSpy) -> None:
        """Com código de teste configurado a planilha ganha `Teste`, não `Enviado`."""
        # Given
        meta_session.set(MetaCredentials("token-1", "123", "TEST1"))

        # When
        ConversionService().send(NUMBER)

        # Then
        assert sheet.updates == [
            (NUMBER, {"meta status": "Teste", "meta dt envio": "13/12/2026"})
        ]

    def test_sent_date_is_the_shop_day(
        self, sheet: SheetSpy, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """23h30 em São Paulo já é o dia seguinte em UTC: a data gravada é a da loja."""
        # Given
        late = datetime(2026, 12, 14, 2, 30, tzinfo=UTC)
        for module in (service_module, validation, payload):
            monkeypatch.setattr(module, "datetime", frozen_datetime(late))

        # When
        ConversionService().send(NUMBER)

        # Then
        assert sheet.updates[0][1]["meta dt envio"] == "13/12/2026"

    def test_logs_the_proof_of_delivery(
        self, sheet: SheetSpy, logged: list[tuple[object, dict]]
    ) -> None:
        """O comprovante (pedido, eventos recebidos, rastreio e modo) fica no log."""
        # Given / When
        ConversionService().send(NUMBER)

        # Then
        [(event, extra)] = logged
        assert event.value == "META_CONVERSION_SENT"
        assert extra == {
            "order": NUMBER,
            "events_received": 1,
            "fbtrace_id": "",
            "test_mode": False,
        }

    def test_sheet_is_written_only_after_meta_answers(
        self, monkeypatch: pytest.MonkeyPatch, meta_events: Callable[[], list[dict]]
    ) -> None:
        """Gravar antes marcaria como enviado algo que a Meta ainda não recebeu."""
        # Given
        calls_at_write: list[int] = []
        spy = SheetSpy(
            {NUMBER: order()},
            on_update=lambda: calls_at_write.append(len(meta_events())),
        )
        monkeypatch.setattr(repository_module, "data_source", spy)

        # When
        ConversionService().send(NUMBER)

        # Then
        assert calls_at_write == [1]


@pytest.mark.usefixtures("configured")
class TestConversionServiceAlreadySent:
    @pytest.mark.parametrize("status", ["Enviado", "  Enviado  "])
    def test_is_success_without_calling_meta(
        self,
        monkeypatch: pytest.MonkeyPatch,
        meta_events: Callable[[], list[dict]],
        status: str,
    ) -> None:
        """Repetir o envio de um pedido já enviado é sucesso e não duplica o evento."""
        # Given
        spy = SheetSpy({NUMBER: order(**{SheetCols.META_STATUS: status})})
        monkeypatch.setattr(repository_module, "data_source", spy)

        # When
        ConversionService().send(NUMBER)

        # Then
        assert meta_events() == []
        assert spy.updates == []

    def test_skips_validation(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Pedido já enviado e hoje vencido continua sendo sucesso."""
        # Given
        spy = SheetSpy(
            {
                NUMBER: order(
                    **{
                        PaymentCols.DATE.slot(1): "01/01/2026",
                        SheetCols.META_STATUS: "Enviado",
                    }
                )
            }
        )
        monkeypatch.setattr(repository_module, "data_source", spy)

        # When / Then
        ConversionService().send(NUMBER)

    @pytest.mark.parametrize("status", ["Teste", "Negado"])
    def test_test_and_refused_are_sent_again(
        self, monkeypatch: pytest.MonkeyPatch, status: str
    ) -> None:
        """Só `Enviado` encerra o pedido; `Teste` e `Negado` podem ser enviados de novo."""
        # Given
        spy = SheetSpy({NUMBER: order(**{SheetCols.META_STATUS: status})})
        monkeypatch.setattr(repository_module, "data_source", spy)

        # When
        ConversionService().send(NUMBER)

        # Then
        assert [fields["meta status"] for _, fields in spy.updates] == ["Enviado"]


class TestConversionServicePreconditions:
    def test_without_credentials_the_sheet_is_not_read(self, sheet: SheetSpy) -> None:
        """Sem credencial da Meta não vale gastar a leitura da planilha."""
        # Given
        service = ConversionService()

        # When / Then
        with pytest.raises(MetaNotConfiguredError):
            service.send(NUMBER)
        assert sheet.fetched == []

    @pytest.mark.usefixtures("configured")
    def test_unknown_order_does_not_call_meta(
        self, sheet: SheetSpy, meta_events: Callable[[], list[dict]]
    ) -> None:
        """Pedido que a planilha não tem não chega à Meta."""
        # Given
        service = ConversionService()

        # When / Then
        with pytest.raises(OrderNotFoundError):
            service.send("99999,0")
        assert meta_events() == []
        assert sheet.updates == []

    @pytest.mark.usefixtures("configured")
    @pytest.mark.parametrize(
        ("cells", "payment", "error"),
        [
            ({SheetCols.META_STATUS: "Ignorado"}, "13/12/2026", OrderIgnoredError),
            (
                {SheetCols.CUSTOMER_PHONE: "", SheetCols.CUSTOMER_EMAIL: ""},
                "13/12/2026",
                NoContactError,
            ),
            ({}, "", NoPaymentDateError),
            ({}, "05/12/2026", OutsideWindowError),
            ({SheetCols.TOTAL: "0,00"}, "13/12/2026", ZeroTotalError),
        ],
    )
    def test_invalid_order_is_blocked_before_meta(
        self,
        monkeypatch: pytest.MonkeyPatch,
        meta_events: Callable[[], list[dict]],
        cells: dict[str, str],
        payment: str,
        error: type[Exception],
    ) -> None:
        """Entre a busca na tela e o clique o pedido mudou: a regra barra antes de enviar."""
        # Given
        spy = SheetSpy({NUMBER: order(**{PaymentCols.DATE.slot(1): payment, **cells})})
        monkeypatch.setattr(repository_module, "data_source", spy)

        # When / Then
        with pytest.raises(error):
            ConversionService().send(NUMBER)
        assert meta_events() == []
        assert spy.updates == []


@pytest.mark.usefixtures("configured")
class TestConversionServiceMetaErrors:
    @pytest.mark.parametrize(
        "failure",
        [
            requests.exceptions.ConnectionError("sem rede"),
            requests.exceptions.Timeout("lenta"),
            meta_error_response(500, 1),
            meta_error_response(429, 4),
            meta_error_response(400, 17),
        ],
    )
    def test_unavailable_writes_nothing(
        self, sheet: SheetSpy, meta_fault: Callable[[object], None], failure: object
    ) -> None:
        """Instabilidade da Meta não pode travar o pedido: nada é gravado e dá para tentar de novo."""
        # Given
        meta_fault(failure)

        # When / Then
        with pytest.raises(MetaUnavailableError):
            ConversionService().send(NUMBER)
        assert sheet.updates == []

    @pytest.mark.parametrize("code", [190, 102, 10, 200, 299])
    def test_credential_error_writes_nothing(
        self, sheet: SheetSpy, meta_fault: Callable[[object], None], code: int
    ) -> None:
        """Credencial recusada não é culpa do pedido: nada é gravado."""
        # Given
        meta_fault(meta_error_response(400, code))

        # When / Then
        with pytest.raises(MetaAuthError):
            ConversionService().send(NUMBER)
        assert sheet.updates == []

    def test_rejected_event_marks_refused_and_raises(
        self, sheet: SheetSpy, meta_fault: Callable[[object], None]
    ) -> None:
        """Evento recusado fica `Negado` na planilha, sem data, e o erro chega a quem chamou."""
        # Given
        meta_fault(meta_error_response(400, 100))

        # When / Then
        with pytest.raises(MetaRejectedError):
            ConversionService().send(NUMBER)
        assert sheet.updates == [
            (NUMBER, {"meta status": "Negado", "meta dt envio": ""})
        ]

    def test_nothing_is_logged_as_sent_on_failure(
        self,
        sheet: SheetSpy,
        meta_fault: Callable[[object], None],
        logged: list[tuple[object, dict]],
    ) -> None:
        """Sem resposta da Meta não há comprovante de entrega."""
        # Given
        meta_fault(meta_error_response(400, 100))

        # When / Then
        with pytest.raises(MetaRejectedError):
            ConversionService().send(NUMBER)
        assert logged == []
