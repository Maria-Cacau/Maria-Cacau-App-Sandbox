"""`to_datetime`: data da planilha nos dois formatos.

Cenários:
- dd/mm/aaaa e dd/mm/aa dão o mesmo dia;
- vazio, outro formato e dia inexistente levantam `ValueError`;
- fuso da loja: São Paulo, 3 horas atrás de UTC em dezembro.
"""

from datetime import datetime

import pytest

from maria_cacau.backend.utils import TIMEZONE, to_datetime


class TestToDatetime:
    @pytest.mark.parametrize("raw", ["13/12/2026", "13/12/26"])
    def test_both_formats_give_the_same_day(self, raw: str) -> None:
        """A planilha mistura ano com 4 e com 2 dígitos."""
        # Given / When
        parsed = to_datetime(raw)

        # Then
        assert parsed == datetime(2026, 12, 13)

    @pytest.mark.parametrize("raw", ["", "2026-12-13", "31/02/2026", "ontem", "13/12"])
    def test_unreadable_date_raises(self, raw: str) -> None:
        """Data fora dos dois formatos não vira dia."""
        # Given / When / Then
        with pytest.raises(ValueError):
            to_datetime(raw)


class TestTimezone:
    def test_shop_timezone_is_sao_paulo(self) -> None:
        """O dia da loja é o de São Paulo (UTC-3 em dezembro), não o da máquina."""
        # Given
        instant = datetime(2026, 12, 13, 12, 0, tzinfo=TIMEZONE)

        # When
        offset = instant.utcoffset()

        # Then
        assert offset is not None and offset.total_seconds() == -3 * 3600
