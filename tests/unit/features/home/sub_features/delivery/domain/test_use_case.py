"""`DeliveryUseCase`: entregas e pagamentos pendentes do dia viram o resumo da tela e o relatório.

Cenários:
- entregas e pagamentos buscados com a mesma data;
- data do rótulo em dia/mês; totais de pedidos, pendentes e tipos de entrega;
- tipos ordenados do maior para o menor, com empate pelo nome, e a quantidade com milhar;
- pendências na tabela com valor em reais;
- relatório com e sem pendências, e sem entregas.

Fora deste arquivo: a leitura da planilha, a resposta HTTP e o filtro "falta pagar > 0" (backend).
"""

from maria_cacau.features.home.sub_features.delivery.domain.models import (
    CarrierRowModel,
    DeliveriesSummary,
    DeliveryCount,
    PendentRowModel,
    PendentTableRowModel,
)
from maria_cacau.features.home.sub_features.delivery.domain.use_case import (
    DeliveryUseCase,
)
from tests.mocks.reports import SpyDeliveryRepository


def _summary(*counts: tuple[str, int], total: int | None = None) -> DeliveriesSummary:
    deliveries = [DeliveryCount(type=kind, count=count) for kind, count in counts]
    return DeliveriesSummary(
        unique=len(deliveries),
        total=sum(c for _, c in counts) if total is None else total,
        deliveries=deliveries,
    )


def _pendent(number: str, name: str, kind: str, phone: str, amount: float) -> PendentRowModel:
    return PendentRowModel(number=number, name=name, phone=phone, delivery_type=kind, amount_pendent=amount)


def _run(deliveries: DeliveriesSummary, pendent: list[PendentRowModel], date: str = "05/12/26"):
    use_case = DeliveryUseCase()
    use_case.repository = SpyDeliveryRepository(deliveries, pendent)
    return use_case, use_case.get_summary(date)


class TestDeliveryUseCaseSummary:
    def test_both_queries_use_the_same_date(self) -> None:
        """Entregas e pagamentos pendentes são buscados para a data pedida."""
        # Given
        deliveries = _summary(("Motoboy", 1))

        # When
        use_case, _ = _run(deliveries, [], date="09/01/27")

        # Then
        assert sorted(use_case.repository.dates) == [("deliveries", "09/01/27"), ("payments", "09/01/27")]

    def test_date_and_stats(self) -> None:
        """Rótulo só com dia/mês; totais vêm de cada lista."""
        # Given
        deliveries = _summary(("Motoboy", 3), ("Sedex", 1), ("Fábrica", 2))
        pendent = [_pendent("1", "Ana", "Motoboy", "11", 10.0), _pendent("2", "Bia", "Sedex", "21", 5.0)]

        # When
        _, summary = _run(deliveries, pendent, date="07/01/27")

        # Then
        assert (summary.date, summary.date_label) == ("07/01/27", "07/01")
        assert (summary.stats.total, summary.stats.pendent, summary.stats.carriers) == (6, 2, 3)

    def test_total_comes_from_the_backend_not_from_the_rows(self) -> None:
        """O total de pedidos é o do backend, não a soma das linhas exibidas."""
        # Given
        deliveries = _summary(("Motoboy", 2), total=9)

        # When
        _, summary = _run(deliveries, [])

        # Then
        assert summary.stats.total == 9

    def test_carriers_sorted_by_count_then_name(self) -> None:
        """Maior quantidade primeiro; empate em ordem alfabética; milhar na quantidade."""
        # Given
        deliveries = _summary(("Sedex", 2), ("Motoboy", 1500), ("Fábrica", 2), ("Retira", 2000))

        # When
        _, summary = _run(deliveries, [])

        # Then
        assert summary.carrier_rows == [
            CarrierRowModel(label="Retira", value=2000, text="2.000"),
            CarrierRowModel(label="Motoboy", value=1500, text="1.500"),
            CarrierRowModel(label="Fábrica", value=2, text="2"),
            CarrierRowModel(label="Sedex", value=2, text="2"),
        ]

    def test_pendent_rows_show_the_amount_in_reais(self) -> None:
        """Cada pendência mostra número, nome, tipo, telefone e o valor no formato brasileiro."""
        # Given
        pendent = [
            _pendent("26766", "Ana", "Motoboy", "11 90000-0001", 1234.5),
            _pendent("26767", "Bia", "Sedex", "21 90000-0002", 0.99),
        ]

        # When
        _, summary = _run(_summary(("Motoboy", 1)), pendent)

        # Then
        assert summary.pendent_rows == [
            PendentTableRowModel("26766", "Ana", "Motoboy", "11 90000-0001", "R$ 1.234,50"),
            PendentTableRowModel("26767", "Bia", "Sedex", "21 90000-0002", "R$ 0,99"),
        ]


class TestDeliveryUseCaseReport:
    def test_report_without_pendencies(self) -> None:
        """Sem pendências o relatório diz que não há nenhuma; o total é o do backend e os tipos seguem a ordem recebida."""
        # Given
        deliveries = _summary(("Sedex", 1), ("Motoboy", 3), total=9)

        # When
        _, summary = _run(deliveries, [], date="05/12/26")

        # Then
        assert summary.report == (
            "Para o dia 05/12/26 temos: 9 pedido(s)\n"
            "Sedex = 1\n"
            "Motoboy = 3\n"
            "\n"
            "Sem nenhuma pendência!"
        )

    def test_report_with_pendencies(self) -> None:
        """Uma linha por pendência. O valor sai cru ("25.5", sem R$ nem vírgula) depois de "$:": é intencional,
        definido pelo dono, ao contrário da tabela da tela, que formata em reais."""
        # Given
        pendent = [
            _pendent("10", "Ana", "Motoboy", "11 1", 25.5),
            _pendent("11", "Bia", "Sedex", "21 2", 100.0),
        ]

        # When
        _, summary = _run(_summary(("Motoboy", 1)), pendent, date="06/12/26")

        # Then
        assert summary.report == (
            "Para o dia 06/12/26 temos: 1 pedido(s)\n"
            "Motoboy = 1\n"
            "\n"
            "Falta(m) pagar:\n"
            "10 -> Ana | Motoboy | 11 1 | $: 25.5\n"
            "11 -> Bia | Sedex | 21 2 | $: 100.0"
        )

    def test_report_without_deliveries(self) -> None:
        """Dia sem entregas: total zero e sem linhas de tipo."""
        # Given
        deliveries = _summary()

        # When
        _, summary = _run(deliveries, [], date="05/12/26")

        # Then
        assert summary.report == "Para o dia 05/12/26 temos: 0 pedido(s)\n\n\nSem nenhuma pendência!"
