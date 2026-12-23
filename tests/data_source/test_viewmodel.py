"""`_SheetsViewModel`: leitura por data e por número e gravação do Meta, sobre a planilha falsa.

Cenários de `fetch`:
- pedidos de um dia, de vários dias não seguidos e de um dia sem pedido;
- data da célula e da busca nos dois formatos de ano;
- mais de 100 intervalos de linhas (lote da API); linha maior que o cabeçalho é erro;
- colunas achadas pelo título (caixa, quebra de linha, título alternativo), em qualquer posição;
- sem a coluna da data: erro.

Cenários de `fetch_by_order_number`:
- "90003" acha "90003,0"; ponto e hífen valem como vírgula; pedido ausente é `None`;
- depois de uma busca, célula editada, linha inserida acima ou último pedido apagado não enganam a próxima;
- sem a coluna do pedido: erro.

Cenários de `update_order`:
- Status e data gravados na célula certa do pedido certo, sem tocar no resto, e achados pelos títulos
  literais da planilha;
- com o app aberto: linha inserida acima, coluna inserida antes das colunas do Meta ou antes do
  pedido, título da coluna trocado;
- pedido ausente, coluna ausente e falha do Google: erro e nada gravado.

- cache da linha do pedido: a segunda busca do mesmo pedido lê só a linha; outro pedido ou linha trocada lê a
  coluna PEDIDO de novo; linha curta volta completa.

Fora deste arquivo: erros do Google (cota, rede, aba renomeada) e a contagem de chamadas da cota.
"""

import pytest

from maria_cacau_backend.data_source import SheetCols
from maria_cacau_backend.data_source._viewmodel import _SheetsViewModel
from maria_cacau_backend.data_source.errors._errors import (
    OrderNotFoundError,
    SheetColumnNotFoundError,
    SheetWriteError,
    UnexpectedSheetStructureError,
)
from tests.mocks.sheet import SheetBuilder

HEADER = ["Pedido", "Data", "Total", "Meta Status", "Meta Dt Envio"]


def grid() -> list[list[str]]:
    return [
        list(HEADER),
        ["90001,0", "07/12/2026", "25,00"],
        ["90002,0", "08/12/26", "10,00", "Enviado", "05/12/2026"],
        ["90003,0", "08/12/2026", "30,00"],
        ["90004,0", "15/12/2026", "40,00"],
    ]


def view_model(builder: SheetBuilder) -> _SheetsViewModel:
    return _SheetsViewModel(builder.client, "planilha")


class TestFetch:
    def test_returns_only_orders_of_the_day(self) -> None:
        """Os pedidos do dia chegam com todas as colunas, pelo título em minúsculas."""
        # Given
        vm = view_model(SheetBuilder(grid()))

        # When
        result = vm.fetch({"08/12/2026"})

        # Then
        assert result == [
            {
                "pedido": "90002,0",
                "data": "08/12/26",
                "total": "10,00",
                "meta status": "Enviado",
                "meta dt envio": "05/12/2026",
            },
            {
                "pedido": "90003,0",
                "data": "08/12/2026",
                "total": "30,00",
                "meta status": "",
                "meta dt envio": "",
            },
        ]

    @pytest.mark.parametrize("requested", ["08/12/2026", "08/12/26"])
    def test_cell_with_two_or_four_digit_year_matches_either_request(
        self, requested: str
    ) -> None:
        """ "08/12/26" e "08/12/2026" na planilha são o mesmo dia, qualquer que seja o formato pedido."""
        # Given
        vm = view_model(SheetBuilder(grid()))

        # When
        result = vm.fetch({requested})

        # Then
        assert [row["pedido"] for row in result] == ["90002,0", "90003,0"]

    def test_several_days_not_next_to_each_other(self) -> None:
        """Dias com linhas separadas trazem cada pedido, na ordem da planilha."""
        # Given
        vm = view_model(SheetBuilder(grid()))

        # When
        result = vm.fetch({"15/12/2026", "07/12/2026"})

        # Then
        assert [row["pedido"] for row in result] == ["90001,0", "90004,0"]

    def test_short_rows_are_padded_to_the_header(self) -> None:
        """A API corta as células vazias do fim: o pedido volta com todas as colunas do cabeçalho."""
        # Given
        vm = view_model(SheetBuilder(grid()))

        # When
        [order] = vm.fetch({"07/12/2026"})

        # Then
        assert order == {
            "pedido": "90001,0",
            "data": "07/12/2026",
            "total": "25,00",
            "meta status": "",
            "meta dt envio": "",
        }

    def test_day_without_orders_is_empty(self) -> None:
        """Nenhuma linha no dia: lista vazia."""
        # Given
        vm = view_model(SheetBuilder(grid()))

        # When
        result = vm.fetch({"09/12/2026"})

        # Then
        assert result == []

    def test_more_than_one_batch_of_ranges_is_read(self) -> None:
        """101 pedidos do mesmo dia, em linhas não vizinhas, passam do primeiro lote de 100 intervalos."""
        # Given
        rows = [list(HEADER)]
        for n in range(101):
            rows.append([f"{n},0", "07/12/2026", "1,00"])
            rows.append([f"x{n},0", "08/12/2026", "1,00"])
        vm = view_model(SheetBuilder(rows))

        # When
        result = vm.fetch({"07/12/2026"})

        # Then
        assert [row["pedido"] for row in result] == [f"{n},0" for n in range(101)]

    def test_row_longer_than_header_is_an_error(self) -> None:
        """Dado fora das colunas do cabeçalho indica planilha com outra estrutura."""
        # Given
        rows = grid()
        rows[1].extend(["", "", "sobra"])
        vm = view_model(SheetBuilder(rows))

        # When / Then
        with pytest.raises(UnexpectedSheetStructureError):
            vm.fetch({"07/12/2026"})

    @pytest.mark.parametrize(
        "header",
        [
            ["Total", "DATA", "Pedido"],
            ["Pedido", "Total", "Data\nPostagem"],
            ["Pedido", "  data   postagem ", "Total"],
        ],
    )
    def test_date_column_is_found_by_title_wherever_it_is(
        self, header: list[str]
    ) -> None:
        """O título decide a coluna: caixa, quebra de linha e o nome alternativo valem, em qualquer posição."""
        # Given
        date_col = next(i for i, title in enumerate(header) if "data" in title.lower())
        row = ["x"] * len(header)
        row[date_col] = "07/12/2026"
        vm = view_model(SheetBuilder([header, row]))

        # When
        result = vm.fetch({"07/12/2026"})

        # Then
        assert len(result) == 1

    def test_without_date_column_is_an_error(self) -> None:
        """Sem a coluna da data, ler tudo devolveria pedidos de outros dias."""
        # Given
        vm = view_model(SheetBuilder([["Pedido", "Total"], ["90001,0", "25,00"]]))

        # When / Then
        with pytest.raises(SheetColumnNotFoundError) as error:
            vm.fetch({"07/12/2026"})
        assert error.value.column == "data"


class TestFetchByOrderNumber:
    @pytest.mark.parametrize("typed", ["90003", "90003.0", "90003-0", " 90003 "])
    def test_number_finds_the_order(self, typed: str) -> None:
        """Sem separador vale ",0"; ponto e hífen são a vírgula."""
        # Given
        vm = view_model(SheetBuilder(grid()))

        # When
        result = vm.fetch_by_order_number(typed)

        # Then
        assert result == {
            "pedido": "90003,0",
            "data": "08/12/2026",
            "total": "30,00",
            "meta status": "",
            "meta dt envio": "",
        }

    def test_cell_without_comma_matches_the_number(self) -> None:
        """A célula do pedido sem a vírgula também é achada."""
        # Given
        rows = grid()
        rows.append(["90005", "09/12/2026", "5,00"])
        vm = view_model(SheetBuilder(rows))

        # When
        result = vm.fetch_by_order_number("90005,0")

        # Then
        assert result["total"] == "5,00"

    def test_missing_order_is_none(self) -> None:
        """Pedido que não está na planilha não é erro."""
        # Given
        vm = view_model(SheetBuilder(grid()))

        # When
        result = vm.fetch_by_order_number("99999")

        # Then
        assert result is None

    def test_second_lookup_sees_the_edited_cell(self) -> None:
        """Quem edita a planilha com o app aberto não é desmentido pela busca anterior."""
        # Given
        builder = SheetBuilder(grid())
        vm = view_model(builder)
        vm.fetch_by_order_number("90003")
        builder.grid[3][2] = "99,00"

        # When
        result = vm.fetch_by_order_number("90003")

        # Then
        assert result["total"] == "99,00"

    def test_second_lookup_of_the_same_order_does_not_reread_the_order_column(
        self,
    ) -> None:
        """Linha já localizada: a segunda busca lê só a linha, não a coluna PEDIDO inteira."""
        # Given
        builder = SheetBuilder(grid())
        vm = view_model(builder)
        vm.fetch_by_order_number("90003")
        builder.worksheet.batch_reads.clear()

        # When
        result = vm.fetch_by_order_number("90003")

        # Then
        assert builder.worksheet.column_reads == [1]
        assert builder.worksheet.batch_reads == [["4:4"]]
        assert result["pedido"] == "90003,0"

    def test_other_order_is_a_cache_miss(self) -> None:
        """Pedido ainda não localizado lê a coluna PEDIDO de novo."""
        # Given
        builder = SheetBuilder(grid())
        vm = view_model(builder)
        vm.fetch_by_order_number("90003")

        # When
        result = vm.fetch_by_order_number("90004")

        # Then
        assert builder.worksheet.column_reads == [1, 1]
        assert result["pedido"] == "90004,0"

    def test_stale_row_is_a_cache_miss(self) -> None:
        """Linha guardada que mudou de dono obriga a ler a coluna PEDIDO de novo."""
        # Given
        builder = SheetBuilder(grid())
        vm = view_model(builder)
        vm.fetch_by_order_number("90003")
        builder.insert_row(1, ["90000,0", "01/12/2026", "1,00"])

        # When
        vm.fetch_by_order_number("90003")

        # Then
        assert builder.worksheet.column_reads == [1, 1]

    def test_second_lookup_after_row_inserted_above(self) -> None:
        """A linha guardada passa a ser de outro pedido: a busca acha o pedido onde ele foi parar."""
        # Given
        builder = SheetBuilder(grid())
        vm = view_model(builder)
        vm.fetch_by_order_number("90003")
        builder.insert_row(1, ["90000,0", "01/12/2026", "1,00"])

        # When
        result = vm.fetch_by_order_number("90003")

        # Then
        assert result["pedido"] == "90003,0"
        assert result["total"] == "30,00"

    def test_second_lookup_after_last_order_was_deleted(self) -> None:
        """Pedido da última linha apagado depois de achado volta `None`."""
        # Given
        builder = SheetBuilder(grid())
        vm = view_model(builder)
        number = "90004,0"
        vm.fetch_by_order_number(number)
        builder.delete_row(4)

        # When
        result = vm.fetch_by_order_number(number)

        # Then
        assert result is None

    def test_without_order_column_is_an_error(self) -> None:
        """Sem a coluna do pedido não há como achá-lo."""
        # Given
        vm = view_model(SheetBuilder([["Data", "Total"], ["07/12/2026", "25,00"]]))

        # When / Then
        with pytest.raises(SheetColumnNotFoundError) as error:
            vm.fetch_by_order_number("90001")
        assert error.value.column == "pedido"


class TestUpdateOrder:
    def test_writes_status_and_date_in_the_orders_row(self) -> None:
        """Os dois valores vão para as colunas Meta do pedido pedido; o resto da planilha fica igual."""
        # Given
        builder = SheetBuilder(grid())

        # When
        view_model(builder).update_order(
            "90003", {"meta status": "Enviado", "meta dt envio": "13/12/2026"}
        )

        # Then
        assert builder.grid == [
            list(HEADER),
            ["90001,0", "07/12/2026", "25,00"],
            ["90002,0", "08/12/26", "10,00", "Enviado", "05/12/2026"],
            ["90003,0", "08/12/2026", "30,00", "Enviado", "13/12/2026"],
            ["90004,0", "15/12/2026", "40,00"],
        ]

    def test_meta_columns_are_found_by_their_literal_titles(self) -> None:
        """Os títulos "Meta Status" e "Meta Dt Envio" da planilha são os que o enum de colunas nomeia."""
        # Given
        builder = SheetBuilder(
            [["Pedido", "Meta Status", "Meta Dt Envio"], ["90001,0"]]
        )

        # When
        view_model(builder).update_order(
            "90001",
            {SheetCols.META_STATUS: "Enviado", SheetCols.META_SENT: "13/12/2026"},
        )

        # Then
        assert builder.grid[1] == ["90001,0", "Enviado", "13/12/2026"]

    def test_writes_only_the_given_field(self) -> None:
        """Gravar só o status não apaga a data que já estava lá."""
        # Given
        builder = SheetBuilder(grid())

        # When
        view_model(builder).update_order("90002,0", {"meta status": "Erro"})

        # Then
        assert builder.grid[2] == ["90002,0", "08/12/26", "10,00", "Erro", "05/12/2026"]

    def test_row_inserted_above_with_app_open(self) -> None:
        """Linha inserida acima: a gravação vai para o pedido certo, não para a linha antiga."""
        # Given
        builder = SheetBuilder(grid())
        vm = view_model(builder)
        vm.update_order("90003", {"meta status": "Erro"})
        builder.insert_row(1, ["90000,0", "01/12/2026", "1,00"])

        # When
        vm.update_order("90003", {"meta status": "Enviado"})

        # Then
        assert builder.grid == [
            list(HEADER),
            ["90000,0", "01/12/2026", "1,00"],
            ["90001,0", "07/12/2026", "25,00"],
            ["90002,0", "08/12/26", "10,00", "Enviado", "05/12/2026"],
            ["90003,0", "08/12/2026", "30,00", "Enviado"],
            ["90004,0", "15/12/2026", "40,00"],
        ]

    def test_column_inserted_before_meta_columns_with_app_open(self) -> None:
        """Coluna nova antes das colunas do Meta: o valor cai nas colunas pelo título, e a nova fica vazia."""
        # Given
        builder = SheetBuilder(grid())
        vm = view_model(builder)
        vm.fetch_by_order_number("90003")
        builder.insert_column(3, "Obs")

        # When
        vm.update_order(
            "90003", {"meta status": "Enviado", "meta dt envio": "13/12/2026"}
        )

        # Then
        assert builder.grid == [
            ["Pedido", "Data", "Total", "Obs", "Meta Status", "Meta Dt Envio"],
            ["90001,0", "07/12/2026", "25,00", ""],
            ["90002,0", "08/12/26", "10,00", "", "Enviado", "05/12/2026"],
            ["90003,0", "08/12/2026", "30,00", "", "Enviado", "13/12/2026"],
            ["90004,0", "15/12/2026", "40,00", ""],
        ]

    def test_column_inserted_before_order_column_with_app_open(self) -> None:
        """Coluna nova antes do pedido: o pedido é achado na coluna onde está agora."""
        # Given
        builder = SheetBuilder(grid())
        vm = view_model(builder)
        vm.fetch_by_order_number("90003")
        builder.insert_column(0, "Id", "z")

        # When
        vm.update_order("90003", {"meta status": "Enviado"})

        # Then
        assert builder.grid == [
            ["Id", "Pedido", "Data", "Total", "Meta Status", "Meta Dt Envio"],
            ["z", "90001,0", "07/12/2026", "25,00"],
            ["z", "90002,0", "08/12/26", "10,00", "Enviado", "05/12/2026"],
            ["z", "90003,0", "08/12/2026", "30,00", "Enviado"],
            ["z", "90004,0", "15/12/2026", "40,00"],
        ]

    def test_column_inserted_before_order_only_with_order_last(self) -> None:
        """Com o pedido na última coluna, a coluna nova antes dele desloca só o pedido."""
        # Given
        rows = [
            ["Meta Status", "Meta Dt Envio", "Pedido"],
            ["", "", "90001,0"],
            ["", "", "90002,0"],
        ]
        builder = SheetBuilder(rows)
        vm = view_model(builder)
        vm.update_order("90001", {"meta status": "Erro"})
        builder.insert_column(2, "Obs")

        # When
        vm.update_order("90001", {"meta status": "Enviado"})

        # Then
        assert builder.grid == [
            ["Meta Status", "Meta Dt Envio", "Obs", "Pedido"],
            ["Enviado", "", "", "90001,0"],
            ["", "", "", "90002,0"],
        ]

    def test_meta_column_retitled_with_app_open_is_not_written(self) -> None:
        """Título trocado: a coluna que estava ali não é mais a do Meta, e nada é sobrescrito."""
        # Given
        builder = SheetBuilder(grid())
        vm = view_model(builder)
        vm.update_order("90003", {"meta status": "Erro"})
        builder.grid[0][3] = "Observação"

        # When / Then
        with pytest.raises(SheetColumnNotFoundError) as error:
            vm.update_order("90003", {"meta status": "Enviado"})
        assert error.value.column == "meta status"
        assert builder.grid[3] == ["90003,0", "08/12/2026", "30,00", "Erro"]

    def test_missing_order_is_not_created(self) -> None:
        """Pedido que não existe é erro, e a planilha não ganha linha."""
        # Given
        builder = SheetBuilder(grid())

        # When / Then
        with pytest.raises(OrderNotFoundError) as error:
            view_model(builder).update_order("99999", {"meta status": "Enviado"})
        assert error.value.number == "99999"
        assert builder.grid == grid()

    def test_order_deleted_after_being_known_is_not_found(self) -> None:
        """Pedido apagado com o app aberto: nada é gravado na linha que ficou no lugar."""
        # Given
        builder = SheetBuilder(grid())
        vm = view_model(builder)
        vm.update_order("90003", {"meta status": "Erro"})
        builder.delete_row(3)
        before = [list(row) for row in builder.grid]

        # When / Then
        with pytest.raises(OrderNotFoundError):
            vm.update_order("90003", {"meta status": "Enviado"})
        assert builder.grid == before

    def test_missing_second_meta_column_writes_nothing(self) -> None:
        """Se uma das colunas pedidas não existe, a outra também não é gravada."""
        # Given
        rows = grid()
        for row in rows:
            del row[4:]
        builder = SheetBuilder(rows)

        # When / Then
        with pytest.raises(SheetColumnNotFoundError) as error:
            view_model(builder).update_order(
                "90003", {"meta status": "Enviado", "meta dt envio": "13/12/2026"}
            )
        assert error.value.column == "meta dt envio"
        assert builder.grid[3] == ["90003,0", "08/12/2026", "30,00"]

    def test_without_order_column_is_an_error(self) -> None:
        """Sem a coluna do pedido não há como saber a linha."""
        # Given
        builder = SheetBuilder([["Data", "Meta Status"], ["07/12/2026", ""]])

        # When / Then
        with pytest.raises(SheetColumnNotFoundError) as error:
            view_model(builder).update_order("90001", {"meta status": "Enviado"})
        assert error.value.column == "pedido"

    def test_google_refusing_the_write_is_a_write_error(self) -> None:
        """A falha da gravação chega como erro de gravação, com a causa."""
        # Given
        cause = RuntimeError("recusado")
        vm = view_model(SheetBuilder(grid(), write_error=cause))

        # When / Then
        with pytest.raises(SheetWriteError) as error:
            vm.update_order("90003", {"meta status": "Enviado"})
        assert error.value.cause is cause
