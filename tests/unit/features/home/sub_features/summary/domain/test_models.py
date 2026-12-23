"""Models do resumo de produtos: rótulos de exibição e ordem do gráfico.

Cenários:
- quantidade com separador de milhar e unidade;
- número do pedido, contagem de pedidos e resumo do dia;
- rótulos dos totais do período;
- produtos do gráfico do maior para o menor, com empate pelo nome.

Fora deste arquivo: a soma dos produtos (caso de uso) e o desenho das telas.
"""

import pytest

from maria_cacau.features.home.sub_features.summary.domain.models import (
    DayModel,
    OrderModel,
    ProductRowModel,
    ProductsSummaryModel,
    SummaryStatsModel,
)


class TestProductRowModel:
    @pytest.mark.parametrize(("quantity", "label", "total"), [
        (7, "7", "7 un"),
        (999, "999", "999 un"),
        (1234, "1.234", "1.234 un"),
        (1234567, "1.234.567", "1.234.567 un"),
    ])
    def test_labels(self, quantity: int, label: str, total: str) -> None:
        """Milhar com ponto e unidade "un"."""
        # Given
        row = ProductRowModel(name="Bolo", quantity=quantity)

        # When
        labels = (row.quantity_label, row.total_label)

        # Then
        assert labels == (label, total)


class TestOrderModel:
    @pytest.mark.parametrize(("number", "label"), [("26766", "#26766"), ("1", "#1")])
    def test_number_label(self, number: str, label: str) -> None:
        """O número ganha o "#" na frente."""
        # Given
        order = OrderModel(number=number, phone="", delivery_type="", delivery_date="")

        # When
        result = order.number_label

        # Then
        assert result == label


class TestDayModel:
    def test_labels(self) -> None:
        """Pedidos pela quantidade de pedidos e itens pela soma, com milhar."""
        # Given
        orders = [OrderModel(number=str(n), phone="", delivery_type="", delivery_date="") for n in range(3)]
        day = DayModel(
            date="10/12/2026", orders=orders,
            products=[ProductRowModel("Bolo", 1000), ProductRowModel("Ovo", 200)],
        )

        # When
        labels = (day.orders_label, day.summary_label)

        # Then
        assert labels == ("3 pedido(s)", "3 pedido(s) · 1.200 itens")

    def test_labels_of_another_day(self) -> None:
        """Outro dia, outros números: o rótulo não é fixo."""
        # Given
        orders = [OrderModel(number="1", phone="", delivery_type="", delivery_date="")]
        day = DayModel(date="11/12/2026", orders=orders, products=[ProductRowModel("Bolo", 5)])

        # When
        label = day.summary_label

        # Then
        assert label == "1 pedido(s) · 5 itens"


class TestSummaryStatsModel:
    def test_labels(self) -> None:
        """Cada total com separador de milhar; o rodapé acrescenta "un/kits"."""
        # Given
        stats = SummaryStatsModel(orders=1500, items=12345, unique_products=1200)

        # When
        labels = (stats.orders_label, stats.items_label, stats.unique_products_label, stats.total_items_label)

        # Then
        assert labels == ("1.500", "12.345", "1.200", "12.345 un/kits")


class TestProductsSummaryModel:
    def test_chart_products_are_sorted_by_total_then_name(self) -> None:
        """Do maior para o menor; no empate, ordem alfabética do nome."""
        # Given
        summary = ProductsSummaryModel(
            start="", end="", stats=SummaryStatsModel(0, 0, 0), days=[], report="",
            products=[
                ProductRowModel("Trufa", 2), ProductRowModel("Bolo", 9),
                ProductRowModel("Ovo", 2), ProductRowModel("Alfajor", 5),
            ],
        )

        # When
        names = [p.name for p in summary.chart_products]

        # Then
        assert names == ["Bolo", "Alfajor", "Ovo", "Trufa"]
