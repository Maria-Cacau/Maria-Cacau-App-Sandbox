"""`SummaryUseCase`: pedidos do período viram o resumo de produtos, por período e por dia.

Cenários:
- soma por nome sem diferenciar maiúsculas nem espaços nas pontas, exibindo a primeira grafia;
- ordem alfabética sem diferenciar maiúsculas;
- totais: itens, pedidos e produtos únicos;
- pedidos agrupados por data de entrega, na ordem em que as datas aparecem;
- o período pedido chega ao repositório e volta no resumo;
- texto do relatório copiado/salvo, com um e dois dias, e sem pedidos.

Fora deste arquivo: leitura da planilha, a resposta HTTP e os rótulos dos models.
"""

from maria_cacau.features.home.sub_features.summary.domain.models import (
    OrderModel,
    ProductRowModel,
)
from maria_cacau.features.home.sub_features.summary.domain.use_case import (
    SummaryUseCase,
)
from tests.mocks.reports import SpySummaryRepository

DIVIDER = "\n\n" + "-" * 55


def _order(number: str, date: str, *products: tuple[str, int],
           phone: str = "11 90000-0000", delivery_type: str = "Motoboy") -> OrderModel:
    return OrderModel(
        number=number, phone=phone, delivery_type=delivery_type, delivery_date=date,
        products=[ProductRowModel(name=name, quantity=qty) for name, qty in products],
    )


def _summarize(orders: list[OrderModel], start: str = "10/12/2026", end: str = "11/12/2026"):
    use_case = SummaryUseCase()
    use_case._repo = SpySummaryRepository(orders)
    return use_case, use_case.get_summary(start, end)


class TestSummaryUseCaseProducts:
    def test_sums_names_ignoring_case_and_outer_spaces(self) -> None:
        """Mesmo produto escrito de três formas vira uma linha, com a grafia da primeira ocorrência."""
        # Given
        orders = [
            _order("1", "10/12/2026", ("Bolo", 2)),
            _order("2", "10/12/2026", ("  bolo ", 3)),
            _order("3", "11/12/2026", ("BOLO", 4)),
        ]

        # When
        _, summary = _summarize(orders)

        # Then
        assert summary.products == [ProductRowModel(name="Bolo", quantity=9)]

    def test_first_spelling_is_the_first_one_found(self) -> None:
        """Se a primeira grafia é maiúscula, é ela que aparece."""
        # Given
        orders = [_order("1", "10/12/2026", ("BOLO", 1)), _order("2", "10/12/2026", ("bolo", 1))]

        # When
        _, summary = _summarize(orders)

        # Then
        assert [p.name for p in summary.products] == ["BOLO"]

    def test_outer_spaces_are_removed_from_the_shown_name(self) -> None:
        """O nome exibido não carrega os espaços das pontas."""
        # Given
        orders = [_order("1", "10/12/2026", ("  Ovo de Páscoa  ", 1))]

        # When
        _, summary = _summarize(orders)

        # Then
        assert summary.products[0].name == "Ovo de Páscoa"

    def test_products_are_sorted_ignoring_case(self) -> None:
        """"Cereja" fica depois de "banana" mesmo com maiúscula, que na ordenação simples vem antes."""
        # Given
        orders = [_order("1", "10/12/2026", ("banana", 1), ("Cereja", 1), ("abacaxi", 1))]

        # When
        _, summary = _summarize(orders)

        # Then
        assert [p.name for p in summary.products] == ["abacaxi", "banana", "Cereja"]

    def test_internal_spaces_keep_products_apart(self) -> None:
        """"Ovo  Branco" e "Ovo Branco" (espaço duplo no meio) não são o mesmo produto."""
        # Given
        orders = [_order("1", "10/12/2026", ("Ovo Branco", 1), ("Ovo  Branco", 2))]

        # When
        _, summary = _summarize(orders)

        # Then
        assert len(summary.products) == 2


class TestSummaryUseCaseDays:
    def test_orders_are_grouped_by_delivery_date_in_order_of_appearance(self) -> None:
        """Dois pedidos na mesma data ficam no mesmo dia; os dias seguem a ordem dos pedidos."""
        # Given
        first = _order("1", "11/12/2026", ("Bolo", 1))
        second = _order("2", "10/12/2026", ("Bolo", 1))
        third = _order("3", "11/12/2026", ("Ovo", 1))

        # When
        _, summary = _summarize([first, second, third])

        # Then
        assert [(d.date, d.orders) for d in summary.days] == [
            ("11/12/2026", [first, third]),
            ("10/12/2026", [second]),
        ]

    def test_day_products_add_up_only_the_day(self) -> None:
        """O total do dia soma só os pedidos dele; o do período soma todos."""
        # Given
        orders = [
            _order("1", "10/12/2026", ("Bolo", 2), ("Ovo", 1)),
            _order("2", "11/12/2026", ("bolo", 5)),
            _order("3", "10/12/2026", ("Bolo", 1)),
        ]

        # When
        _, summary = _summarize(orders)

        # Then
        assert [d.products for d in summary.days] == [
            [ProductRowModel("Bolo", 3), ProductRowModel("Ovo", 1)],
            [ProductRowModel("Bolo", 5)],
        ]
        assert summary.products == [ProductRowModel("Bolo", 8), ProductRowModel("Ovo", 1)]


class TestSummaryUseCaseStats:
    def test_totals_of_items_orders_and_unique_products(self) -> None:
        """Itens somam as quantidades; pedidos contam a lista; únicos contam os nomes depois de somar."""
        # Given
        orders = [
            _order("1", "10/12/2026", ("Bolo", 2), ("Ovo", 4)),
            _order("2", "11/12/2026", ("BOLO", 3)),
            _order("3", "11/12/2026", ("Trufa", 1), ("Pudim", 1)),
        ]

        # When
        _, summary = _summarize(orders)

        # Then
        assert (summary.stats.items, summary.stats.orders, summary.stats.unique_products) == (11, 3, 4)

    def test_no_orders_gives_an_empty_summary(self) -> None:
        """Sem pedidos tudo zera e as listas ficam vazias."""
        # Given
        orders: list[OrderModel] = []

        # When
        _, summary = _summarize(orders)

        # Then
        assert (summary.stats.items, summary.stats.orders, summary.stats.unique_products) == (0, 0, 0)
        assert (summary.products, summary.days) == ([], [])

    def test_period_goes_to_the_repository_and_back_to_the_summary(self) -> None:
        """O período digitado é o consultado e o exibido."""
        # Given
        orders: list[OrderModel] = []

        # When
        use_case, summary = _summarize(orders, start="01/12/2026", end="07/12/2026")

        # Then
        assert use_case._repo.periods == [("01/12/2026", "07/12/2026")]
        assert (summary.start, summary.end) == ("01/12/2026", "07/12/2026")


class TestSummaryUseCaseReport:
    def test_report_of_two_days(self) -> None:
        """Cabeçalho com o período, totais de cada dia e produtos de cada pedido, separados pela linha de traços."""
        # Given
        orders = [
            _order("100", "10/12/2026", ("Bolo", 2), ("ovo", 1), phone="11 1111", delivery_type="Motoboy"),
            _order("101", "11/12/2026", ("bolo", 3), phone="11 2222", delivery_type="Fábrica"),
        ]

        # When
        _, summary = _summarize(orders, start="10/12/2026", end="11/12/2026")

        # Then
        assert summary.report == (
            "Entre 10/12/2026 e 11/12/2026 há 2 pedido(s)\n"
            "   5 -> Bolo\n"
            "   1 -> ovo\n"
            + DIVIDER
            + "\n\n\n>> Dia 10/12/2026 - 1 pedido(s)\n"
            "   2 -> Bolo\n"
            "   1 -> ovo\n"
            "\n\n\n>> Dia 11/12/2026 - 1 pedido(s)\n"
            "   3 -> Bolo\n"
            + DIVIDER
            + "\n\n\n>> Dia 10/12/2026 - 1 pedido(s)"
            "\n\nPedido: 100 | Motoboy | 11 1111\n"
            "   2 -> Bolo\n"
            "   1 -> ovo\n"
            "\n\n\n>> Dia 11/12/2026 - 1 pedido(s)"
            "\n\nPedido: 101 | Fábrica | 11 2222\n"
            "   3 -> bolo\n"
        )

    def test_report_counts_the_orders_of_each_day(self) -> None:
        """Num dia com dois pedidos o cabeçalho do dia diz 2 e os dois pedidos aparecem."""
        # Given
        orders = [
            _order("1", "10/12/2026", ("Bolo", 1), phone="A", delivery_type="Sedex"),
            _order("2", "10/12/2026", ("Ovo", 12), phone="B", delivery_type="Motoboy"),
        ]

        # When
        _, summary = _summarize(orders, start="10/12/2026", end="10/12/2026")

        # Then
        assert summary.report == (
            "Entre 10/12/2026 e 10/12/2026 há 2 pedido(s)\n"
            "   1 -> Bolo\n"
            "  12 -> Ovo\n"
            + DIVIDER
            + "\n\n\n>> Dia 10/12/2026 - 2 pedido(s)\n"
            "   1 -> Bolo\n"
            "  12 -> Ovo\n"
            + DIVIDER
            + "\n\n\n>> Dia 10/12/2026 - 2 pedido(s)"
            "\n\nPedido: 1 | Sedex | A\n"
            "   1 -> Bolo\n"
            "\n\nPedido: 2 | Motoboy | B\n"
            "  12 -> Ovo\n"
        )

    def test_report_without_orders(self) -> None:
        """Sem pedidos o relatório traz só o cabeçalho e as duas linhas de traços."""
        # Given
        orders: list[OrderModel] = []

        # When
        _, summary = _summarize(orders, start="01/12/2026", end="02/12/2026")

        # Then
        assert summary.report == "Entre 01/12/2026 e 02/12/2026 há 0 pedido(s)\n" + DIVIDER + DIVIDER

    def test_quantities_wider_than_the_column_are_not_cut(self) -> None:
        """Quantidade com 5 dígitos passa da coluna de 4 sem cortar."""
        # Given
        orders = [_order("1", "10/12/2026", ("Bolo", 12345))]

        # When
        _, summary = _summarize(orders, end="10/12/2026")

        # Then
        assert "12345 -> Bolo\n" in summary.report
