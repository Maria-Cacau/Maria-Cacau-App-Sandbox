"""`validate`: regra dos 7 dias do envio para a Meta, no backend, e a concordância com a tela.

Cenários de `validate`:
- pagamento hoje, no 7º dia, no 8º dia e em data futura (fronteiras da janela);
- datas nos dois formatos da planilha, com espaços ao redor;
- data ausente, vazia ou inválida: `NoPaymentDateError`;
- "hoje" no fuso da loja perto da meia-noite, com a máquina em outro fuso.

Cenário de concordância:
- backend e tela decidem igual nas fronteiras de 7 e 8 dias.

Cenários de `validate` das demais regras:
- pedido ignorado (com espaços ao redor); outros status não barram;
- contato: telefone ou e-mail, cada um sozinho basta; vazio ou só espaços nos dois barra;
- total: zero, negativo, ilegível, vazio ou ausente barram; centavos e milhar passam;
- ordem: ignorado, contato, data, prazo e total, nessa ordem.

Fora deste arquivo: o evento enviado e o que o serviço grava (service).
"""

from datetime import UTC, date, datetime

import pytest

from maria_cacau.backend.data_source import PaymentCols, SheetCols
from maria_cacau.backend.features.orders.subfeatures.conversion import \
    validation
from maria_cacau.backend.features.orders.subfeatures.conversion.errors import (
    NoContactError, NoPaymentDateError, OrderIgnoredError, OutsideWindowError,
    ZeroTotalError)
from maria_cacau.backend.features.orders.subfeatures.conversion.validation import \
    validate
from maria_cacau.backend.utils import TIMEZONE
from maria_cacau.features.home.sub_features.meta_conversion.domain.models import \
    ConversionState
from tests.mocks.clock import days_ago, frozen_datetime
from tests.mocks.orders import conversion_order, sheet_order

TODAY = date(2031, 3, 5)
NOW = datetime(2031, 3, 5, 12, 0, tzinfo=TIMEZONE)


class TestValidateWindow:
    @pytest.mark.parametrize("fmt", ["%d/%m/%Y", "%d/%m/%y"])
    @pytest.mark.parametrize(("age", "accepted"), [(0, True), (7, True), (8, False), (-1, True), (-8, True)])
    def test_window_boundaries(self, age: int, accepted: bool, fmt: str) -> None:
        """O pagamento vale até o 7º dia; do 8º em diante o envio é barrado."""
        # Given
        order = sheet_order(days_ago(TODAY, age, fmt))

        # When / Then
        if accepted:
            validate(order, now=NOW)
        else:
            with pytest.raises(OutsideWindowError):
                validate(order, now=NOW)

    def test_date_with_surrounding_spaces_is_accepted(self) -> None:
        """A célula da planilha pode vir com espaços; a data continua valendo."""
        # Given
        order = sheet_order(f" {days_ago(TODAY, 7)} ")

        # When / Then
        validate(order, now=NOW)

    @pytest.mark.parametrize("payment", ["", "   ", "2031-03-05", "31/02/2031", "ontem"])
    def test_invalid_payment_date_is_rejected(self, payment: str) -> None:
        """Sem data legível não há como contar a janela."""
        # Given
        order = sheet_order(payment)

        # When / Then
        with pytest.raises(NoPaymentDateError):
            validate(order, now=NOW)

    def test_missing_payment_column_is_rejected(self) -> None:
        """Pedido sem a coluna da data se comporta como data vazia."""
        # Given
        order = sheet_order()
        del order[PaymentCols.DATE.slot(1)]

        # When / Then
        with pytest.raises(NoPaymentDateError):
            validate(order, now=NOW)


class TestValidateShopTimezone:
    @pytest.mark.parametrize(("instant", "payment", "accepted"), [
        (datetime(2031, 3, 6, 2, 30, tzinfo=UTC), "26/02/2031", True),
        (datetime(2031, 3, 6, 2, 30, tzinfo=UTC), "25/02/2031", False),
        (datetime(2031, 3, 6, 3, 30, tzinfo=UTC), "26/02/2031", False),
    ])
    def test_today_is_the_shop_day_not_the_machine_day(
        self, monkeypatch: pytest.MonkeyPatch,
        instant: datetime, payment: str, accepted: bool,
    ) -> None:
        """23h30 em São Paulo já é o dia seguinte em UTC: a janela conta o dia da loja."""
        # Given
        monkeypatch.setattr(validation, "datetime", frozen_datetime(instant))
        order = sheet_order(payment)

        # When / Then
        if accepted:
            validate(order)
        else:
            with pytest.raises(OutsideWindowError):
                validate(order)


class TestValidateAgreesWithFront:
    @pytest.mark.parametrize("age", [7, 8])
    def test_same_window_decision(self, age: int) -> None:
        """Tela e backend contam a janela igual: o que a tela libera, o backend aceita."""
        # Given
        payment = days_ago(TODAY, age)
        front_allows = conversion_order(first_payment_date=payment).state(TODAY) is ConversionState.READY

        # When
        try:
            validate(sheet_order(payment), now=NOW)
            backend_allows = True
        except OutsideWindowError:
            backend_allows = False

        # Then
        assert front_allows is backend_allows


class TestValidateIgnored:
    @pytest.mark.parametrize("status", ["Ignorado", "  Ignorado  "])
    def test_ignored_order_is_rejected(self, status: str) -> None:
        """Pedido marcado para não enviar não vai, mesmo com tudo certo."""
        # Given
        order = sheet_order(**{SheetCols.META_STATUS: status})

        # When / Then
        with pytest.raises(OrderIgnoredError):
            validate(order, now=NOW)

    @pytest.mark.parametrize("status", ["", "Teste", "Negado", "ignorado"])
    def test_other_status_does_not_block(self, status: str) -> None:
        """Só `Ignorado` barra; `Negado` e `Teste` podem ser reenviados."""
        # Given
        order = sheet_order(**{SheetCols.META_STATUS: status})

        # When / Then
        validate(order, now=NOW)


class TestValidateContact:
    @pytest.mark.parametrize(("phone", "email"), [
        ("11 90000-0001", ""),
        ("", "cliente@example.com"),
        ("   ", "cliente@example.com"),
        ("11 90000-0001", "   "),
    ])
    def test_any_contact_is_enough(self, phone: str, email: str) -> None:
        """Telefone ou e-mail, cada um sozinho, basta."""
        # Given
        order = sheet_order(**{SheetCols.CUSTOMER_PHONE: phone, SheetCols.CUSTOMER_EMAIL: email})

        # When / Then
        validate(order, now=NOW)

    @pytest.mark.parametrize(("phone", "email"), [("", ""), ("   ", "  "), ("", "   ")])
    def test_no_contact_is_rejected(self, phone: str, email: str) -> None:
        """Sem telefone e sem e-mail a Meta não reconheceria o cliente."""
        # Given
        order = sheet_order(**{SheetCols.CUSTOMER_PHONE: phone, SheetCols.CUSTOMER_EMAIL: email})

        # When / Then
        with pytest.raises(NoContactError):
            validate(order, now=NOW)

    def test_missing_contact_columns_are_rejected(self) -> None:
        """Pedido sem as colunas de contato conta como sem contato."""
        # Given
        order = sheet_order()
        del order[SheetCols.CUSTOMER_PHONE]
        del order[SheetCols.CUSTOMER_EMAIL]

        # When / Then
        with pytest.raises(NoContactError):
            validate(order, now=NOW)


class TestValidateTotal:
    @pytest.mark.parametrize("total", ["25,00", "0,01", "1.234,56", "10"])
    def test_positive_total_is_accepted(self, total: str) -> None:
        """Qualquer valor acima de zero passa, inclusive um centavo."""
        # Given
        order = sheet_order(**{SheetCols.TOTAL: total})

        # When / Then
        validate(order, now=NOW)

    @pytest.mark.parametrize("total", ["0", "0,00", "-5,00", "-0,01", "", "abc", "R$ 25,00"])
    def test_zero_negative_or_unreadable_total_is_rejected(self, total: str) -> None:
        """Total zerado, negativo ou ilegível indica pedido cancelado."""
        # Given
        order = sheet_order(**{SheetCols.TOTAL: total})

        # When / Then
        with pytest.raises(ZeroTotalError):
            validate(order, now=NOW)

    def test_missing_total_column_is_rejected(self) -> None:
        """Sem a coluna do total o valor é zero."""
        # Given
        order = sheet_order()
        del order[SheetCols.TOTAL]

        # When / Then
        with pytest.raises(ZeroTotalError):
            validate(order, now=NOW)


class TestValidateOrder:
    def test_ignored_wins_over_everything(self) -> None:
        """Pedido ignorado é o primeiro aviso, mesmo com todo o resto errado."""
        # Given
        order = sheet_order(
            "", **{SheetCols.META_STATUS: "Ignorado", SheetCols.CUSTOMER_PHONE: "",
                   SheetCols.CUSTOMER_EMAIL: "", SheetCols.TOTAL: "0"},
        )

        # When / Then
        with pytest.raises(OrderIgnoredError):
            validate(order, now=NOW)

    def test_no_contact_wins_over_date_and_total(self) -> None:
        """Sem contato vem antes da data e do total."""
        # Given
        order = sheet_order(
            "", **{SheetCols.CUSTOMER_PHONE: "", SheetCols.CUSTOMER_EMAIL: "", SheetCols.TOTAL: "0"},
        )

        # When / Then
        with pytest.raises(NoContactError):
            validate(order, now=NOW)

    def test_missing_date_wins_over_total(self) -> None:
        """Sem data vem antes do total."""
        # Given
        order = sheet_order("", **{SheetCols.TOTAL: "0"})

        # When / Then
        with pytest.raises(NoPaymentDateError):
            validate(order, now=NOW)

    def test_window_wins_over_total(self) -> None:
        """Fora do prazo vem antes do total zerado."""
        # Given
        order = sheet_order(days_ago(TODAY, 8), **{SheetCols.TOTAL: "0"})

        # When / Then
        with pytest.raises(OutsideWindowError):
            validate(order, now=NOW)
