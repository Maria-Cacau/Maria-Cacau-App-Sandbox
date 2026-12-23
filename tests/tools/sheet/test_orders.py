"""Conteúdo das planilhas de teste.

Cenários:
- a planilha principal tem todos os pedidos do modo de teste e mais os reservados para a planilha;
- todo pedido diz o que testa, e nenhum número se repete;
- a outra planilha tem, no mesmo dia, um resultado diferente do da principal;
- o pedido Ignorado está marcado, e os reservados para envio estão sem status e pagos hoje.
"""

from datetime import datetime

from maria_cacau_backend.data_source.sheet_mapper import PaymentCols, SheetCols
from maria_cacau_backend.testing.data import HEADER, rows
from maria_cacau_backend.utils import TIMEZONE, DateFormat
from tools.sheet import access, orders


def column(sheet: str, title: str) -> dict[str, str]:
    """O valor da coluna em cada pedido da planilha."""
    header, *rows = orders.grid(sheet)
    return {
        row[header.index(SheetCols.ORDER)]: row[header.index(title)] for row in rows
    }


class TestOrders:
    def test_main_sheet_has_the_app_orders_and_the_reserved_ones(self):
        # When
        header, *grid_rows = orders.grid(orders.MAIN)
        app_rows = rows()

        # Then
        assert header == HEADER
        assert grid_rows[: len(app_rows)] == app_rows
        assert [row[0] for row in grid_rows[len(app_rows) :]] == [
            "91010,0",
            "91011,0",
            "91012,0",
            "91013,0",
            "91014,0",
        ]

    def test_every_order_says_what_it_tests_and_is_unique(self):
        # When
        numbers = [
            row[0] for sheet in access.sheet_ids() for row in orders.grid(sheet)[1:]
        ]

        # Then
        assert sorted(numbers) == sorted(orders.PURPOSE)
        assert all(
            number in orders.table(orders.MAIN) + orders.table(orders.OTHER)
            for number in numbers
        )

    def test_other_sheet_gives_another_result_on_the_same_day(self):
        # When
        main = [
            n
            for n, day in column(orders.MAIN, SheetCols.DELIVERY_DATE).items()
            if day == "08/12/2026"
        ]
        other = [
            n
            for n, day in column(orders.OTHER, SheetCols.DELIVERY_DATE).items()
            if day == "08/12/2026"
        ]

        # Then
        assert (len(main), len(other)) == (2, 1)

    def test_reserved_orders_are_ready_for_their_scenario(self):
        # Given
        today = datetime.now(TIMEZONE).strftime(DateFormat.BR_FULL)

        # When
        status = column(orders.MAIN, SheetCols.META_STATUS)
        paid = column(orders.MAIN, PaymentCols.DATE.slot(1))

        # Then
        assert status["91010,0"] == "Ignorado"
        assert {
            (status[n], paid[n]) for n in ("91011,0", "91012,0", "91013,0", "91014,0")
        } == {("", today)}
