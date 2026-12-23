"""`OrdersRepository`: linhas da planilha viram DataFrame com os valores numéricos convertidos.

Cenários:
- período e número buscados com os argumentos recebidos;
- sem linhas ou pedido inexistente: DataFrame vazio;
- valores no formato brasileiro (milhar com ponto, vírgula decimal) convertidos nas colunas financeiras,
  de produto (quantidade, preço, total) e de parcela; vazio, texto e coluna ausente;
- colunas que não são de valor (número do pedido) ficam como texto.

Fora deste arquivo: a montagem do pedido (mapper) e a ordenação (serviço).
"""

import pytest

from maria_cacau_backend.data_source import PaymentCols, ProductCols, SheetCols
from maria_cacau_backend.features.orders import repository as repository_module
from maria_cacau_backend.features.orders.repository import OrdersRepository
from tests.mocks.data_source import MockDataSource


def _use(monkeypatch: pytest.MonkeyPatch, sheet: MockDataSource) -> OrdersRepository:
    monkeypatch.setattr(repository_module, "data_source", sheet)
    return OrdersRepository()


class TestOrdersRepositoryPeriod:
    def test_asks_the_sheet_for_the_period(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Início e fim chegam à planilha na ordem certa."""
        # Given
        sheet = MockDataSource(rows=[{SheetCols.ORDER: "1"}])
        repository = _use(monkeypatch, sheet)

        # When
        frame = repository.get_by_period("01/12/2026", "07/12/2026")

        # Then
        assert sheet.calls == [("period", "01/12/2026", "07/12/2026")]
        assert len(frame) == 1

    def test_no_rows_gives_an_empty_frame(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Período sem pedidos devolve DataFrame vazio."""
        # Given
        repository = _use(monkeypatch, MockDataSource())

        # When
        frame = repository.get_by_period("01/12/2026", "07/12/2026")

        # Then
        assert frame.empty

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
            PaymentCols.AMOUNT.slot(1): "15,00",
            PaymentCols.AMOUNT.slot(6): "2.000,10",
        }

        # When
        frame = _use(monkeypatch, MockDataSource(rows=[row])).get_by_period(
            "01/12/2026", "07/12/2026"
        )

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
            PaymentCols.AMOUNT.slot(1): 15.0,
            PaymentCols.AMOUNT.slot(6): 2000.1,
        }

    @pytest.mark.parametrize("raw", ["", "abc", "R$ x", " "])
    def test_empty_or_invalid_numbers_become_zero(
        self, monkeypatch: pytest.MonkeyPatch, raw: str
    ) -> None:
        """Célula vazia ou com texto vira zero, em vez de derrubar a consulta."""
        # Given
        row = {
            SheetCols.AMOUNT_PENDENT: raw,
            ProductCols.QTY.slot(1): raw,
            PaymentCols.AMOUNT.slot(1): raw,
        }

        # When
        frame = _use(monkeypatch, MockDataSource(rows=[row])).get_by_period(
            "01/12/2026", "07/12/2026"
        )

        # Then
        assert frame.iloc[0].to_dict() == {
            SheetCols.AMOUNT_PENDENT: 0.0,
            ProductCols.QTY.slot(1): 0.0,
            PaymentCols.AMOUNT.slot(1): 0.0,
        }

    def test_only_the_known_slots_are_converted(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Quantidade do 8º produto e valor da 7ª parcela não existem e ficam como vieram."""
        # Given
        row = {ProductCols.QTY.slot(8): "1,5", PaymentCols.AMOUNT.slot(7): "2,5"}

        # When
        frame = _use(monkeypatch, MockDataSource(rows=[row])).get_by_period(
            "01/12/2026", "07/12/2026"
        )

        # Then
        assert frame.iloc[0].to_dict() == row


class TestOrdersRepositoryNumber:
    def test_asks_the_sheet_for_the_number_and_converts(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Uma linha só, com os valores já convertidos."""
        # Given
        sheet = MockDataSource(
            by_number={SheetCols.ORDER: "5,0", SheetCols.TOTAL: "7,5"}
        )

        # When
        frame = _use(monkeypatch, sheet).get_by_number("5")

        # Then
        assert sheet.calls == [("number", "5")]
        assert frame.iloc[0].to_dict() == {SheetCols.ORDER: "5,0", SheetCols.TOTAL: 7.5}

    def test_missing_order_gives_an_empty_frame(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Pedido inexistente devolve DataFrame vazio."""
        # Given
        repository = _use(monkeypatch, MockDataSource(by_number=None))

        # When
        frame = repository.get_by_number("5")

        # Then
        assert frame.empty
