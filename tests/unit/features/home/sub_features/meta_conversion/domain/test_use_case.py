"""`MetaConversionUseCase`: o que a tela mostra de um pedido e o envio.

Cenários de `get_order`:
- o "hoje" da janela de 7 dias é o dia da loja: 23h30 em São Paulo (já é o dia seguinte em UTC)
  ainda envia o pagamento do 7º dia, 00h30 não;
- aviso: pronto, pronto com dados incompletos, já enviado com e sem data, recusado, ignorado,
  vencido (com a data e o prazo), sem contato, sem data de pagamento; o aviso do prazo e o do
  pedido tratado vencem o de dado faltando; sem contato vence sem data;
- nota de dados faltando: só com o pedido pronto; frase com um, dois, três e quatro itens, na
  ordem e-mail, CEP, cidade, sobrenome, com a primeira letra maiúscula;
- linhas do pedido (número, cliente, valor, pagamento) e dos dados enviados (telefone, e-mail,
  nome, CEP, cidade), com e sem valor.

Cenários de `send`:
- envia o número e devolve a data do dia da loja em dd/mm/aa; se o envio falha, o erro passa.

Cenários de `connect`:
- entrar de novo na área e enviar não repetem o `PUT /meta`; quem envia sem ter conectado conecta antes;
- falha ou credencial ausente deixam a sessão sem Meta, e a próxima tentativa envia.

Fora deste arquivo: a regra do estado em si (models), o corpo da resposta (mapper) e a tela.
"""

from datetime import UTC, datetime

import pytest

from maria_cacau.core import session
from maria_cacau.core.error import ErrorModel
from maria_cacau.core.network import HTTPMethod
from maria_cacau.features.home.sub_features.meta_conversion.domain import (
    use_case as use_case_module,
)
from maria_cacau.features.home.sub_features.meta_conversion.domain.models import (
    NoticeLevel,
)
from maria_cacau.features.home.sub_features.meta_conversion.domain.use_case import (
    MetaConversionUseCase,
)
from maria_cacau.testing import seed_meta_credentials
from tests.mocks.clock import frozen_datetime
from tests.mocks.orders import conversion_order
from tests.mocks.settings import BackendSpy, install_backend

NOON = datetime(2026, 12, 13, 15, 0, tzinfo=UTC)


def screen_of(monkeypatch: pytest.MonkeyPatch, **fields: object):
    """Tela do pedido com a data de hoje fixa em 13/12/2026, no dia da loja."""
    monkeypatch.setattr(use_case_module, "datetime", frozen_datetime(NOON))
    use_case = MetaConversionUseCase()
    order = conversion_order(**fields)
    monkeypatch.setattr(use_case.repository, "get_order", lambda number: order)
    return use_case.get_order(order.number)


class TestMetaConversionUseCaseShopDay:
    @pytest.mark.parametrize(("instant", "payment", "can_send"), [
        (datetime(2031, 3, 6, 2, 30, tzinfo=UTC), "26/02/2031", True),
        (datetime(2031, 3, 6, 2, 30, tzinfo=UTC), "25/02/2031", False),
        (datetime(2031, 3, 6, 3, 30, tzinfo=UTC), "26/02/2031", False),
    ])
    def test_can_send_follows_the_shop_day(
        self, monkeypatch: pytest.MonkeyPatch,
        instant: datetime, payment: str, can_send: bool,
    ) -> None:
        """A tela libera o envio conforme o dia em São Paulo, não o da máquina."""
        # Given
        monkeypatch.setattr(use_case_module, "datetime", frozen_datetime(instant))
        use_case = MetaConversionUseCase()
        order = conversion_order(first_payment_date=payment)
        monkeypatch.setattr(use_case.repository, "get_order", lambda number: order)

        # When
        screen = use_case.get_order(order.number)

        # Then
        assert screen.can_send is can_send


class TestMetaConversionUseCaseNotice:
    @pytest.mark.parametrize(("fields", "level", "text"), [
        ({"zip_code": "01310-100", "city": "São Paulo - SP"}, NoticeLevel.SUCCESS, "Pronto para enviar"),
        ({}, NoticeLevel.WARNING, "Pode ser enviado, com dados incompletos"),
        ({"meta_status": "Enviado", "meta_sent_at": "10/12/26"}, NoticeLevel.ERROR, "Já enviado para a Meta em 10/12/26"),
        ({"meta_status": "Enviado", "meta_sent_at": "11/12/26"}, NoticeLevel.ERROR, "Já enviado para a Meta em 11/12/26"),
        ({"meta_status": "Enviado", "meta_sent_at": None}, NoticeLevel.ERROR, "Já enviado para a Meta"),
        ({"meta_status": "Enviado", "meta_sent_at": ""}, NoticeLevel.ERROR, "Já enviado para a Meta"),
        ({"meta_status": "Teste", "meta_sent_at": "10/12/26"}, NoticeLevel.ERROR, "Já enviado para a Meta em 10/12/26"),
        ({"meta_status": "Negado"}, NoticeLevel.ERROR, "A Meta recusou este pedido"),
        ({"meta_status": "Ignorado"}, NoticeLevel.ERROR, "Marcado para não enviar"),
        ({"first_payment_date": "05/12/2026"}, NoticeLevel.ERROR, "Fora do prazo da Meta — pagamento em 05/12/26, limite de 7 dias"),
        ({"first_payment_date": "01/12/26"}, NoticeLevel.ERROR, "Fora do prazo da Meta — pagamento em 01/12/26, limite de 7 dias"),
        ({"customer_phone": None, "customer_email": None}, NoticeLevel.ERROR, "Sem telefone e sem e-mail — não é possível enviar"),
        ({"first_payment_date": None}, NoticeLevel.ERROR, "Sem data do 1º pagamento — não é possível enviar"),
        ({"first_payment_date": None, "customer_phone": None}, NoticeLevel.ERROR, "Sem data do 1º pagamento — não é possível enviar"),
        ({"first_payment_date": None, "customer_email": None}, NoticeLevel.ERROR, "Sem data do 1º pagamento — não é possível enviar"),
        ({"first_payment_date": None, "customer_phone": None, "customer_email": None}, NoticeLevel.ERROR, "Sem telefone e sem e-mail — não é possível enviar"),
    ])
    def test_notice(
        self, monkeypatch: pytest.MonkeyPatch, fields: dict, level: NoticeLevel, text: str
    ) -> None:
        """Cada situação do pedido tem o seu aviso, com o nível e o texto exatos."""
        # Given / When
        screen = screen_of(monkeypatch, **fields)

        # Then
        assert (screen.notice.level, screen.notice.text) == (level, text)

    @pytest.mark.parametrize(("fields", "can_send"), [
        ({}, True),
        ({"meta_status": "Enviado"}, False),
        ({"first_payment_date": "05/12/2026"}, False),
        ({"first_payment_date": None}, False),
        ({"customer_phone": None, "customer_email": None}, False),
    ])
    def test_can_send_only_when_ready(self, monkeypatch: pytest.MonkeyPatch, fields: dict, can_send: bool) -> None:
        """O botão de envio só vale para pedido pronto."""
        # Given / When
        screen = screen_of(monkeypatch, **fields)

        # Then
        assert screen.can_send is can_send

    def test_number_is_the_order_number(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """A tela traz o número do pedido buscado."""
        # Given / When
        screen = screen_of(monkeypatch, number="91002,1")

        # Then
        assert screen.number == "91002,1"


class TestMetaConversionUseCaseNote:
    @pytest.mark.parametrize(("fields", "note"), [
        ({"zip_code": "01310-100", "city": "São Paulo"},
         None),
        ({"customer_email": None, "zip_code": "01310-100", "city": "São Paulo"},
         "Sem e-mail — a Meta terá menos chance de reconhecer o cliente"),
        ({"zip_code": None, "customer_email": "a@example.com", "city": "São Paulo"},
         "Sem CEP — a Meta terá menos chance de reconhecer o cliente"),
        ({"city": None, "customer_email": "a@example.com", "zip_code": "01310-100"},
         "Sem cidade — a Meta terá menos chance de reconhecer o cliente"),
        ({"customer_name": "Cliente", "customer_email": "a@example.com", "zip_code": "01310-100", "city": "São Paulo"},
         "Sem sobrenome — a Meta terá menos chance de reconhecer o cliente"),
        ({"customer_email": None, "zip_code": None, "city": "São Paulo"},
         "Sem e-mail e sem CEP — a Meta terá menos chance de reconhecer o cliente"),
        ({"customer_email": None, "zip_code": None, "city": None},
         "Sem e-mail, sem CEP e sem cidade — a Meta terá menos chance de reconhecer o cliente"),
        ({"customer_email": None, "zip_code": None, "city": None, "customer_name": "Cliente"},
         "Sem e-mail, sem CEP, sem cidade e sem sobrenome — a Meta terá menos chance de reconhecer o cliente"),
        ({"customer_email": "a@example.com", "zip_code": None, "city": None, "customer_name": "Cliente"},
         "Sem CEP, sem cidade e sem sobrenome — a Meta terá menos chance de reconhecer o cliente"),
    ])
    def test_note_lists_what_is_missing(self, monkeypatch: pytest.MonkeyPatch, fields: dict, note: str | None) -> None:
        """A nota diz exatamente o que falta, na ordem da tela, em uma frase só."""
        # Given / When
        screen = screen_of(monkeypatch, **fields)

        # Then
        assert screen.note == note

    @pytest.mark.parametrize("fields", [
        {"meta_status": "Enviado"},
        {"first_payment_date": "05/12/2026"},
        {"first_payment_date": None},
        {"customer_phone": None, "customer_email": None},
    ])
    def test_no_note_when_the_order_cannot_be_sent(self, monkeypatch: pytest.MonkeyPatch, fields: dict) -> None:
        """Pedido que não pode ser enviado já tem aviso de erro; a nota de dados faltando não aparece."""
        # Given / When
        screen = screen_of(monkeypatch, zip_code=None, city=None, **fields)

        # Then
        assert screen.note is None


class TestMetaConversionUseCaseRows:
    def test_order_rows(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Número, cliente, valor em reais e dia do pagamento, na ordem da tela."""
        # Given / When
        screen = screen_of(
            monkeypatch, number="91002,1", customer_name="Outra Pessoa", total=1234.5,
            first_payment_date="01/12/2026",
        )

        # Then
        assert [(r.label, r.value, r.mono) for r in screen.order_rows] == [
            ("Pedido", "91002,1", True),
            ("Cliente", "Outra Pessoa", False),
            ("Valor total", "R$ 1.234,50", True),
            ("1º pagamento", "01/12/26", True),
        ]

    @pytest.mark.parametrize("payment", [None, "ontem"])
    def test_payment_row_without_a_readable_date(self, monkeypatch: pytest.MonkeyPatch, payment: str | None) -> None:
        """Sem data legível a linha diz que não foi informada."""
        # Given / When
        screen = screen_of(monkeypatch, first_payment_date=payment)

        # Then
        assert screen.order_rows[3].value == "não informado"

    def test_data_rows_with_everything_filled(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Telefone e e-mail aparecem; nome, CEP e cidade só marcam que estão ok."""
        # Given / When
        screen = screen_of(monkeypatch, zip_code="01310-100", city="São Paulo - SP")

        # Then
        assert [(r.label, r.value, r.mono, r.ok) for r in screen.data_rows] == [
            ("Telefone", "11 90000-0001", True, True),
            ("E-mail", "cliente@example.com", False, True),
            ("Nome e sobrenome", "", False, True),
            ("CEP", "", False, True),
            ("Cidade / UF", "", False, True),
        ]

    def test_data_rows_with_everything_missing(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Cada dado ausente fica marcado como não informado e com problema."""
        # Given / When
        screen = screen_of(
            monkeypatch, customer_name="Cliente", customer_phone=None, customer_email=None,
            zip_code=None, city=None, first_payment_date="13/12/2026",
        )

        # Then
        assert [(r.label, r.value, r.mono, r.ok) for r in screen.data_rows] == [
            ("Telefone", "não informado", False, False),
            ("E-mail", "não informado", False, False),
            ("Nome e sobrenome", "sem sobrenome", False, False),
            ("CEP", "não informado", False, False),
            ("Cidade / UF", "não informado", False, False),
        ]

    @pytest.mark.parametrize(("name", "ok"), [
        ("Cliente Um", True),
        ("Cliente Um Dois", True),
        ("Cliente", False),
        ("  Cliente  ", False),
        ("", False),
    ])
    def test_name_row_needs_a_last_name(self, monkeypatch: pytest.MonkeyPatch, name: str, ok: bool) -> None:
        """Nome com uma palavra só não tem sobrenome."""
        # Given / When
        screen = screen_of(monkeypatch, customer_name=name)

        # Then
        assert screen.data_rows[2].ok is ok

    @pytest.mark.parametrize("empty", ["", None])
    def test_empty_text_counts_as_missing(self, monkeypatch: pytest.MonkeyPatch, empty: str | None) -> None:
        """Texto vazio e nulo valem o mesmo: dado ausente."""
        # Given / When
        screen = screen_of(monkeypatch, customer_phone=empty, customer_email="a@example.com", zip_code=empty, city=empty)

        # Then
        assert [r.ok for r in screen.data_rows] == [False, True, True, False, False]


class TestMetaConversionUseCaseSend:
    @pytest.mark.parametrize(("instant", "expected"), [
        (datetime(2026, 12, 14, 2, 30, tzinfo=UTC), "13/12/26"),
        (datetime(2026, 12, 14, 3, 30, tzinfo=UTC), "14/12/26"),
    ])
    def test_returns_the_shop_day(
        self, monkeypatch: pytest.MonkeyPatch, instant: datetime, expected: str
    ) -> None:
        """A data do envio é a do dia em São Paulo, em dd/mm/aa."""
        # Given
        monkeypatch.setattr(use_case_module, "datetime", frozen_datetime(instant))
        use_case = MetaConversionUseCase()
        sent: list[str] = []
        monkeypatch.setattr(use_case.repository, "send", sent.append)

        # When
        date_sent = use_case.send("91001,0")

        # Then
        assert date_sent == expected
        assert sent == ["91001,0"]

    def test_error_from_the_backend_passes_through(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Se o envio falha, o erro chega a quem chamou e nenhuma data é devolvida."""
        # Given
        use_case = MetaConversionUseCase()

        def fail(number: str) -> None:
            raise RuntimeError("falhou")

        monkeypatch.setattr(use_case.repository, "send", fail)

        # When / Then
        with pytest.raises(RuntimeError):
            use_case.send("91001,0")


class TestMetaConversionUseCaseConnect:
    @pytest.fixture
    def backend(self) -> BackendSpy:
        return install_backend()

    def test_credentials_go_once_per_session(self, backend: BackendSpy) -> None:
        """Entrar duas vezes na área e enviar um pedido: um `PUT /meta` só."""
        # Given
        seed_meta_credentials()
        use_case = MetaConversionUseCase()

        # When
        use_case.connect()
        MetaConversionUseCase().connect()
        use_case.send("91001,0")

        # Then
        assert backend.calls() == [(HTTPMethod.PUT, "/meta"), (HTTPMethod.PUT, "/orders/91001%2C0/conversion")]

    def test_sending_without_connection_connects_first(self, backend: BackendSpy) -> None:
        """O certificado pode mudar com a tela da Meta já aberta."""
        # Given
        seed_meta_credentials()

        # When
        MetaConversionUseCase().send("91001,0")

        # Then
        assert backend.calls()[0] == (HTTPMethod.PUT, "/meta")

    def test_failure_is_tried_again_on_the_next_entry(self, backend: BackendSpy) -> None:
        # Given
        seed_meta_credentials()
        use_case = MetaConversionUseCase()
        backend.answer(422, {"code": "DS04", "user_message": "u", "dev_message": "d"})
        with pytest.raises(ErrorModel):
            use_case.connect()
        assert session.is_meta_connected is False
        backend.answer(200)

        # When
        use_case.connect()

        # Then
        assert session.is_meta_connected is True
        assert backend.calls() == [(HTTPMethod.PUT, "/meta")] * 2

    def test_missing_credentials_leave_the_session_without_meta(self, backend: BackendSpy) -> None:
        # When
        MetaConversionUseCase().connect()

        # Then
        assert session.is_meta_connected is False
        assert backend.requests == []
