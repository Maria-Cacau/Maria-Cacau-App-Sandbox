"""`event_id_from_order_number`, `event_time_from_payment_date` e `build_event`.

Cenários:
- id do evento: vírgula vira hífen, os dois pedidos `26512,0` e `26512,1` seguem distintos;
- hora do evento: `min(23:59:59 do dia do pagamento em São Paulo, agora)`, nas duas pontas e na
  igualdade; os dois formatos de data; "agora" padrão lido do relógio;
- evento: nome, origem, id, hora, moeda, valor (formato brasileiro, vazio e ausente viram 0).

Fora deste arquivo: o conteúdo de `user_data` (normalizer).
"""

from datetime import UTC, datetime

import pytest

from maria_cacau_backend.data_source import PaymentCols, SheetCols
from maria_cacau_backend.features.orders.subfeatures.conversion.meta import (
    build_event,
    event_id_from_order_number,
    event_time_from_payment_date,
    payload,
)
from maria_cacau_backend.utils import TIMEZONE
from tests.mocks.clock import frozen_datetime

END_OF_DAY_13 = int(datetime(2026, 12, 14, 2, 59, 59, tzinfo=UTC).timestamp())


class TestEventId:
    @pytest.mark.parametrize(
        ("number", "expected"),
        [
            ("26512,1", "26512-1"),
            ("26512,0", "26512-0"),
            (" 26512,1 ", "26512-1"),
            ("26512", "26512"),
        ],
    )
    def test_comma_becomes_hyphen(self, number: str, expected: str) -> None:
        """Só o separador muda: `,0` e `,1` são pedidos diferentes e não podem colidir."""
        # Given / When
        event_id = event_id_from_order_number(number)

        # Then
        assert event_id == expected


class TestEventTime:
    @pytest.mark.parametrize("raw", ["13/12/2026", "13/12/26"])
    def test_past_payment_uses_the_end_of_the_payment_day(self, raw: str) -> None:
        """Pagamento de ontem: 23:59:59 do dia, em São Paulo (02:59:59 UTC do dia seguinte)."""
        # Given
        now = datetime(2026, 12, 14, 10, 0, tzinfo=TIMEZONE)

        # When
        event_time = event_time_from_payment_date(raw, now=now)

        # Then
        assert event_time == END_OF_DAY_13

    def test_payment_today_uses_now(self) -> None:
        """Pagamento de hoje: o fim do dia ainda é futuro, então vale agora."""
        # Given
        now = datetime(2026, 12, 13, 15, 0, tzinfo=TIMEZONE)

        # When
        event_time = event_time_from_payment_date("13/12/2026", now=now)

        # Then
        assert event_time == int(datetime(2026, 12, 13, 18, 0, tzinfo=UTC).timestamp())

    def test_now_equal_to_the_end_of_the_day(self) -> None:
        """No último segundo do dia os dois lados dão o mesmo valor."""
        # Given
        now = datetime(2026, 12, 13, 23, 59, 59, tzinfo=TIMEZONE)

        # When
        event_time = event_time_from_payment_date("13/12/2026", now=now)

        # Then
        assert event_time == END_OF_DAY_13

    def test_one_second_after_the_end_of_the_day(self) -> None:
        """À meia-noite o fim do dia passou e continua valendo."""
        # Given
        now = datetime(2026, 12, 14, 0, 0, 0, tzinfo=TIMEZONE)

        # When
        event_time = event_time_from_payment_date("13/12/2026", now=now)

        # Then
        assert event_time == END_OF_DAY_13

    def test_now_in_another_timezone_is_compared_as_the_same_instant(self) -> None:
        """O mesmo instante em UTC não muda o resultado."""
        # Given
        now = datetime(2026, 12, 13, 18, 0, tzinfo=UTC)

        # When
        event_time = event_time_from_payment_date("13/12/2026", now=now)

        # Then
        assert event_time == int(now.timestamp())

    def test_default_now_reads_the_clock(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Sem `now`, vale o relógio no fuso da loja."""
        # Given
        instant = datetime(2026, 12, 13, 18, 0, tzinfo=UTC)
        monkeypatch.setattr(payload, "datetime", frozen_datetime(instant))

        # When
        event_time = event_time_from_payment_date("13/12/2026")

        # Then
        assert event_time == int(instant.timestamp())

    def test_unreadable_date_raises(self) -> None:
        """Data ilegível não vira hora de evento."""
        # Given / When / Then
        with pytest.raises(ValueError):
            event_time_from_payment_date("ontem")


class TestBuildEvent:
    @pytest.fixture(autouse=True)
    def _clock(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(
            payload,
            "datetime",
            frozen_datetime(datetime(2026, 12, 20, 12, 0, tzinfo=UTC)),
        )

    @staticmethod
    def _order(**cells: str) -> dict[str, str]:
        return {
            SheetCols.ORDER: "26512,1",
            SheetCols.TOTAL: "25,00",
            SheetCols.CUSTOMER_EMAIL: "cliente@example.com",
            PaymentCols.DATE.slot(1): "13/12/2026",
            **cells,
        }

    def test_purchase_event_shape(self) -> None:
        """O evento sai como `Purchase` do site, com id, hora, moeda e valor."""
        # Given
        order = self._order()

        # When
        event = build_event(order)

        # Then
        assert event["event_name"] == "Purchase"
        assert event["action_source"] == "website"
        assert event["event_id"] == "26512-1"
        assert event["event_time"] == END_OF_DAY_13
        assert event["custom_data"] == {"currency": "BRL", "value": 25.0}
        assert set(event) == {
            "event_name",
            "event_id",
            "event_time",
            "action_source",
            "user_data",
            "custom_data",
        }

    def test_user_data_comes_from_the_order(self) -> None:
        """O bloco `user_data` leva os dados do pedido, com hash."""
        # Given
        order = self._order()

        # When
        event = build_event(order)

        # Then
        assert set(event["user_data"]) == {"em", "country"}

    @pytest.mark.parametrize(
        ("total", "value"),
        [
            ("25,00", 25.0),
            ("1.234,56", 1234.56),
            ("99,9", 99.9),
            ("", 0.0),
        ],
    )
    def test_value_reads_the_brazilian_total(self, total: str, value: float) -> None:
        """O total da planilha vira número; vazio vira zero."""
        # Given
        order = self._order(**{SheetCols.TOTAL: total})

        # When
        event = build_event(order)

        # Then
        assert event["custom_data"]["value"] == value

    def test_missing_total_column_is_zero(self) -> None:
        """Sem a coluna do total o valor é zero, não erro."""
        # Given
        order = self._order()
        del order[SheetCols.TOTAL]

        # When
        event = build_event(order)

        # Then
        assert event["custom_data"]["value"] == 0.0

    def test_event_time_never_in_the_future_for_payment_today(self) -> None:
        """Pagamento no dia de hoje: a hora do evento é agora, nunca o fim do dia."""
        # Given
        order = self._order(**{PaymentCols.DATE.slot(1): "20/12/2026"})

        # When
        event = build_event(order)

        # Then
        assert event["event_time"] == int(
            datetime(2026, 12, 20, 12, 0, tzinfo=UTC).timestamp()
        )
