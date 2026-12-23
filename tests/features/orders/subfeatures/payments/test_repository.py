"""`PaymentsRepository`: pedidos de uma data com os valores numéricos convertidos.

Esta classe tem a própria cópia da conversão, por isso repete os casos da conversão do repositório de pedidos.

Cenários:
- a data chega à planilha; sem pedidos, DataFrame vazio;
- linha completa no formato brasileiro: valores financeiros, "vai pagar retira", as 7 vagas de produto e as
  6 de parcela convertidos; a 8ª vaga de produto e a 7ª de parcela ficam como vieram;
- "quanto falta pagar" negativo, vazio e texto: número, e zero para vazio e texto.

Fora deste arquivo: o filtro de pendentes (serviço).
"""

import pytest

from maria_cacau_backend.data_source import PaymentCols, ProductCols, SheetCols
from maria_cacau_backend.features.orders.subfeatures.payments import (
    repository as repository_module,
)
from maria_cacau_backend.features.orders.subfeatures.payments.repository import (
    PaymentsRepository,
)
from tests.mocks.data_source import MockDataSource


def _frame(monkeypatch: pytest.MonkeyPatch, rows: list[dict]):
    sheet = MockDataSource(rows=rows)
    monkeypatch.setattr(repository_module, "data_source", sheet)
    return PaymentsRepository().get_by_date("06/12/2026"), sheet


class TestPaymentsRepository:
    def test_asks_the_sheet_for_the_date(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """A data chega à planilha."""
        # Given
        rows = [{SheetCols.ORDER: "1"}]

        # When
        _, sheet = _frame(monkeypatch, rows)

        # Then
        assert sheet.calls == [("date", "06/12/2026")]

    def test_no_orders_gives_an_empty_frame(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Data sem pedidos devolve DataFrame vazio."""
        # Given
        rows: list[dict] = []

        # When
        frame, _ = _frame(monkeypatch, rows)

        # Then
        assert frame.empty

    def test_pendent_amount_conversion(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Milhar com ponto, vírgula decimal, negativo, vazio e texto."""
        # Given
        amounts = ["1.234,50", "0,01", "-5,00", "", "abc"]

        # When
        frame, _ = _frame(monkeypatch, [{SheetCols.AMOUNT_PENDENT: a} for a in amounts])

        # Then
        assert list(frame[SheetCols.AMOUNT_PENDENT]) == [1234.5, 0.01, -5.0, 0.0, 0.0]

    def test_brazilian_numbers_are_converted(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Cada coluna de valor vira número: milhar com ponto sai, vírgula vira ponto decimal."""
        # Given
        row = {
            SheetCols.ORDER: "26766,0",
            SheetCols.TOTAL: "1.234,56",
            SheetCols.DISCOUNT: "10,5",
            SheetCols.SHIPPING: "6",
            SheetCols.AMOUNT_PENDENT: "-5,25",
            SheetCols.PAY_ON_PICKUP: "1",
            ProductCols.QTY.slot(1): "3",
            ProductCols.PRICE.slot(1): "9,90",
            ProductCols.TOTAL.slot(1): "1.029,70",
            ProductCols.QTY.slot(7): "2",
            ProductCols.PRICE.slot(7): "1.000,5",
            ProductCols.TOTAL.slot(7): "2.001,00",
            PaymentCols.AMOUNT.slot(1): "15,00",
            PaymentCols.AMOUNT.slot(6): "2.000,10",
        }

        # When
        frame, _ = _frame(monkeypatch, [row])

        # Then
        assert frame.iloc[0].to_dict() == {
            SheetCols.ORDER: "26766,0",
            SheetCols.TOTAL: 1234.56,
            SheetCols.DISCOUNT: 10.5,
            SheetCols.SHIPPING: 6.0,
            SheetCols.AMOUNT_PENDENT: -5.25,
            SheetCols.PAY_ON_PICKUP: 1.0,
            ProductCols.QTY.slot(1): 3.0,
            ProductCols.PRICE.slot(1): 9.9,
            ProductCols.TOTAL.slot(1): 1029.7,
            ProductCols.QTY.slot(7): 2.0,
            ProductCols.PRICE.slot(7): 1000.5,
            ProductCols.TOTAL.slot(7): 2001.0,
            PaymentCols.AMOUNT.slot(1): 15.0,
            PaymentCols.AMOUNT.slot(6): 2000.1,
        }

    def test_only_the_known_slots_are_converted(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Quantidade do 8º produto e valor da 7ª parcela não existem e ficam como vieram."""
        # Given
        row = {ProductCols.QTY.slot(8): "1,5", PaymentCols.AMOUNT.slot(7): "2,5"}

        # When
        frame, _ = _frame(monkeypatch, [row])

        # Then
        assert frame.iloc[0].to_dict() == row
