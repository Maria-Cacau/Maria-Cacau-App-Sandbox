"""`ConversionOrderModel`: estado do pedido na tela da Meta e leitura da data de pagamento.

Cenários de `state`:
- pagamento hoje, no 7º dia, no 8º dia e em data futura (fronteiras da janela);
- datas nos dois formatos da planilha (dd/mm/aaaa e dd/mm/aa);
- data ausente ou inválida sem contato válido: dados faltando;
- telefone e e-mail: cada um sozinho basta; sem os dois, dados faltando;
- janela vence a falta de contato; pedido já tratado (Enviado, Negado, Ignorado) vence tudo.

Cenários de `payment_day`:
- os dois formatos devolvem o mesmo dia;
- vazio, nulo, outro formato e dia inexistente devolvem `None`.

Cenários de `has_last_name`:
- nome com um só termo não tem sobrenome; com dois ou mais tem (espaços extras ignorados).

Fora deste arquivo: textos e linhas da tela (use case) e a leitura da resposta (mapper).
"""

from datetime import date

import pytest

from maria_cacau.features.home.sub_features.meta_conversion.domain.models import (
    ConversionState,
)
from tests.mocks.clock import days_ago
from tests.mocks.orders import conversion_order

TODAY = date(2031, 3, 5)


class TestConversionOrderModelState:
    @pytest.mark.parametrize("fmt", ["%d/%m/%Y", "%d/%m/%y"])
    @pytest.mark.parametrize(("age", "expected"), [
        (0, ConversionState.READY),
        (7, ConversionState.READY),
        (8, ConversionState.OUTSIDE_WINDOW),
        (-1, ConversionState.READY),
        (-8, ConversionState.READY),
    ])
    def test_window_boundaries(self, age: int, expected: ConversionState, fmt: str) -> None:
        """O pagamento vale até o 7º dia; do 8º em diante a Meta não aceita mais."""
        # Given
        order = conversion_order(first_payment_date=days_ago(TODAY, age, fmt))

        # When
        state = order.state(TODAY)

        # Then
        assert state is expected

    @pytest.mark.parametrize("payment", [None, "", "2031-03-05", "31/02/2031", "ontem"])
    def test_missing_state_without_valid_payment_date(self, payment: str | None) -> None:
        """Sem data de pagamento legível o envio falharia: faltam dados."""
        # Given
        order = conversion_order(first_payment_date=payment)

        # When
        state = order.state(TODAY)

        # Then
        assert state is ConversionState.MISSING_DATA

    @pytest.mark.parametrize(("phone", "email"), [
        ("11 90000-0001", None),
        (None, "cliente@example.com"),
        ("11 98888-7777", "outro@example.com"),
    ])
    def test_ready_with_any_contact(self, phone: str | None, email: str | None) -> None:
        """Telefone ou e-mail, cada um sozinho, basta para o envio."""
        # Given
        order = conversion_order(customer_phone=phone, customer_email=email)

        # When
        state = order.state(TODAY)

        # Then
        assert state is ConversionState.READY

    @pytest.mark.parametrize("empty", [None, ""])
    def test_missing_state_without_phone_and_email(self, empty: str | None) -> None:
        """Sem telefone e sem e-mail o pedido dentro da janela ainda não pode ser enviado."""
        # Given
        order = conversion_order(customer_phone=empty, customer_email=empty)

        # When
        state = order.state(TODAY)

        # Then
        assert state is ConversionState.MISSING_DATA

    def test_window_wins_over_missing_contact(self) -> None:
        """Fora da janela, o aviso é o do prazo, não o da falta de contato."""
        # Given
        order = conversion_order(
            first_payment_date=days_ago(TODAY, 8), customer_phone=None, customer_email=None,
        )

        # When
        state = order.state(TODAY)

        # Then
        assert state is ConversionState.OUTSIDE_WINDOW

    @pytest.mark.parametrize("status", ["Enviado", "Negado", "Ignorado"])
    def test_handled_wins_over_expired_window(self, status: str) -> None:
        """Pedido com `Meta Status` preenchido já foi tratado, mesmo vencido."""
        # Given
        order = conversion_order(first_payment_date=days_ago(TODAY, 30), meta_status=status)

        # When
        state = order.state(TODAY)

        # Then
        assert state is ConversionState.HANDLED


class TestConversionOrderModelPaymentDay:
    @pytest.mark.parametrize("raw", ["05/03/2031", "05/03/31"])
    def test_both_formats_give_the_same_day(self, raw: str) -> None:
        """A planilha mistura ano com 4 e com 2 dígitos."""
        # Given
        order = conversion_order(first_payment_date=raw)

        # When
        day = order.payment_day()

        # Then
        assert day == date(2031, 3, 5)

    @pytest.mark.parametrize("raw", [None, "", "2031-03-05", "31/02/2031", "05/03"])
    def test_none_for_missing_or_invalid_date(self, raw: str | None) -> None:
        """Data ausente ou fora dos dois formatos não vira dia."""
        # Given
        order = conversion_order(first_payment_date=raw)

        # When
        day = order.payment_day()

        # Then
        assert day is None


class TestConversionOrderModelLastName:
    @pytest.mark.parametrize(("name", "expected"), [
        ("Cliente", False),
        ("  Cliente  ", False),
        ("", False),
        ("Cliente Um", True),
        ("Maria da Silva", True),
    ])
    def test_has_last_name(self, name: str, expected: bool) -> None:
        """Sobrenome existe quando o nome tem pelo menos dois termos."""
        # Given
        order = conversion_order(customer_name=name)

        # When
        result = order.has_last_name

        # Then
        assert result is expected
