"""Entregas: o que a consulta de um dia mostra nos cards, no gráfico e na tabela.

Cenários:
- MCBDD-24: mostra a quantidade de pedidos por tipo de entrega;
- MCBDD-25: só entra o dia consultado;
- MCBDD-26: pendência é só quando falta pagar mais que zero;
- MCBDD-27: pendência mostra pedido, cliente, entrega, telefone e valor;
- MCBDD-28: pedido pendente também conta no total de entregas;
- MCBDD-29: cards, gráfico e tabela concordam;
- MCBDD-30: dia sem pendências mostra "Sem nenhuma pendência";
- MCBDD-31: dia sem entregas mostra os números zerados.
"""

from datetime import date

import pytest

from tests.support.screens.deliveries import DeliveriesScreen, Pendency

_MIXED_DAY = date(2027, 1, 11)


class TestDeliveriesSummary:
    @pytest.mark.scenario("MCBDD-24")
    def test_shows_orders_by_delivery_type(self, deliveries: DeliveriesScreen):
        # Given
        deliveries.set_date(_MIXED_DAY)

        # When
        deliveries.query()

        # Then
        assert list(deliveries.deliveries_by_type.items()) == [
            ("Retirada", 2),
            ("Sedex", 2),
            ("Motoboy", 1),
        ]
        assert deliveries.total_count == "5"

    @pytest.mark.scenario("MCBDD-25")
    def test_only_the_queried_day_is_included(self, deliveries: DeliveriesScreen):
        # Given
        deliveries.set_date(date(2026, 12, 8))

        # When
        deliveries.query()

        # Then
        assert deliveries.total_count == "2"
        assert deliveries.deliveries_by_type == {"Motoboy": 1, "Correio": 1}

    @pytest.mark.scenario("MCBDD-26")
    def test_pendency_only_when_amount_due_is_above_zero(self, deliveries: DeliveriesScreen):
        # Given
        deliveries.set_date(_MIXED_DAY)

        # When
        deliveries.query()

        # Then
        assert deliveries.pendent_count == "2"
        assert [p.amount for p in deliveries.pendencies] == ["R$ 80,00", "R$ 0,01"]

    @pytest.mark.scenario("MCBDD-27")
    def test_pendency_shows_order_customer_delivery_phone_and_amount(
        self, deliveries: DeliveriesScreen
    ):
        # Given
        deliveries.set_date(date(2026, 12, 8))

        # When
        deliveries.query()

        # Then
        assert deliveries.pendencies == [
            Pendency("90002,0", "Cliente Dois", "Motoboy", "11 90000-0002", "R$ 50,00")
        ]

    @pytest.mark.scenario("MCBDD-28")
    def test_pendent_order_also_counts_in_total(self, deliveries: DeliveriesScreen):
        # Given
        deliveries.set_date(date(2026, 12, 8))

        # When
        deliveries.query()

        # Then
        assert deliveries.total_count == "2"
        assert deliveries.pendent_count == "1"

    @pytest.mark.scenario("MCBDD-29")
    def test_cards_chart_and_table_agree(self, deliveries: DeliveriesScreen):
        # Given
        deliveries.set_date(_MIXED_DAY)

        # When
        deliveries.query()

        # Then
        assert sum(deliveries.deliveries_by_type.values()) == int(deliveries.total_count)
        assert len(deliveries.pendencies) == int(deliveries.pendent_count)
        assert len(deliveries.deliveries_by_type) == int(deliveries.carriers_count)

    @pytest.mark.scenario("MCBDD-30")
    def test_day_without_pendencies_shows_notice_instead_of_table(
        self, deliveries: DeliveriesScreen
    ):
        # Given
        deliveries.set_date(date(2026, 12, 7))

        # When
        deliveries.query()

        # Then
        assert deliveries.no_pendency_message == "Sem nenhuma pendência"
        assert deliveries.pendencies == []
        assert deliveries.total_count == "1"

    @pytest.mark.scenario("MCBDD-31")
    def test_day_without_deliveries_shows_zeroed_numbers(self, deliveries: DeliveriesScreen):
        # Given
        deliveries.set_date(date(2026, 12, 9))

        # When
        deliveries.query()

        # Then
        assert not deliveries.is_empty
        assert deliveries.total_count == "0"
        assert deliveries.pendent_count == "0"
        assert deliveries.carriers_count == "0"
