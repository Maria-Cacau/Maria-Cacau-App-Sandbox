"""Funções de `_utils`: datas, número do pedido, título de coluna e faixas de linhas da planilha.

Cenários:
- `normalize_date`: ano de 2 dígitos com espaços ao redor vira 4 dígitos; vazio e data impossível dão `None`;
- `to_datetime`: os dois formatos da planilha; qualquer outro levanta `ValueError`;
- `date_range`: primeiro e último dia incluídos, virando o ano;
- `to_ranges`: linhas seguidas viram um intervalo e cada lote leva até 100 intervalos.

Fora deste arquivo: número do pedido, título de coluna e ano de 2 dígitos no período (cobertos pela leitura e
pela fonte de dados), o que a planilha faz com essas funções (`test_viewmodel.py`) e a validação das
datas recebidas pela fonte de dados (`test_google_sheets.py`).
"""

import pytest

from maria_cacau_backend.data_source import _utils as utils


class TestNormalizeDate:
    @pytest.mark.parametrize(
        ("cell", "expected"),
        [
            ("  07/12/26 ", "07/12/2026"),
        ],
    )
    def test_valid_date_is_written_with_four_digit_year(
        self, cell: str, expected: str
    ) -> None:
        """Os dois formatos da planilha chegam ao mesmo texto."""
        # Given / When
        result = utils.normalize_date(cell)

        # Then
        assert result == expected

    @pytest.mark.parametrize("cell", ["", "31/02/2026"])
    def test_value_that_is_not_a_date_is_none(self, cell: str) -> None:
        """Célula vazia, data impossível ou outro formato não casa com dia nenhum."""
        # Given / When
        result = utils.normalize_date(cell)

        # Then
        assert result is None


class TestToDatetime:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("07/12/2026", (2026, 12, 7)),
            ("07/12/26", (2026, 12, 7)),
            ("31/01/27", (2027, 1, 31)),
        ],
    )
    def test_known_formats_are_parsed(self, value: str, expected: tuple) -> None:
        """Os dois formatos da planilha viram a mesma data."""
        # Given / When
        result = utils.to_datetime(value)

        # Then
        assert (result.year, result.month, result.day) == expected

    @pytest.mark.parametrize("value", ["2026-12-07", "07.12.2026", "", "31/02/2026"])
    def test_unknown_format_raises_value_error(self, value: str) -> None:
        """Formato desconhecido ou data impossível não vira data."""
        # Given / When / Then
        with pytest.raises(ValueError, match="does not match any known date format"):
            utils.to_datetime(value)


class TestDateRange:
    def test_first_and_last_day_are_included(self) -> None:
        """O período vai do primeiro ao último dia, virando o ano."""
        # Given / When
        result = utils.date_range("30/12/2026", "02/01/2027")

        # Then
        assert result == {"30/12/2026", "31/12/2026", "01/01/2027", "02/01/2027"}


class TestToRanges:
    def test_consecutive_rows_share_a_range(self) -> None:
        """Linhas seguidas viram um intervalo; um salto abre outro."""
        # Given / When
        result = utils.to_ranges([2, 3, 4, 7, 9, 10])

        # Then
        assert result == [["2:4", "7:7", "9:10"]]

    @pytest.mark.parametrize(("ranges", "batches"), [(101, [100, 1])])
    def test_batch_holds_up_to_100_ranges(
        self, ranges: int, batches: list[int]
    ) -> None:
        """A API aceita 100 intervalos por chamada; o 101º vai para o lote seguinte."""
        # Given
        isolated_rows = [2 * n for n in range(1, ranges + 1)]

        # When
        result = utils.to_ranges(isolated_rows)

        # Then
        assert [len(batch) for batch in result] == batches
        assert result[0][0] == "2:2"
        assert result[-1][-1] == f"{2 * ranges}:{2 * ranges}"
