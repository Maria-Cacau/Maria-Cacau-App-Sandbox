"""Preencher e conferir a aba Cadastro.

Cenários:
- planilha nova: a única aba, vazia, vira Cadastro; aba com conteúdo não é tocada, e Cadastro nasce ao lado;
- preencher troca tudo que havia, como texto, e devolve quantos pedidos escreveu;
- logo depois de preencher não há diferença; célula trocada e linha a mais são apontadas.
"""

from tests.mocks.google_sheet import FakeSheet, FakeTab
from tools.sheet import generator

_GRID = [["pedido", "data"], ["1,0", "07/12/2026"], ["2,0", "08/12/2026"]]


class TestFill:
    def test_empty_tab_of_a_new_sheet_becomes_the_orders_tab(self):
        # Given
        sheet = FakeSheet("Nova", FakeTab("Página1"))

        # When
        written = generator.fill(sheet, _GRID)

        # Then
        assert written == 2
        assert [(tab.title, tab.values) for tab in sheet.tabs] == [("Cadastro", _GRID)]

    def test_tab_with_content_is_left_alone(self):
        # Given
        notes = FakeTab("Anotações", [["não apagar"]])
        sheet = FakeSheet("Usada", notes)

        # When
        generator.fill(sheet, _GRID)

        # Then
        assert notes.values == [["não apagar"]] and notes.title == "Anotações"
        assert sheet.worksheet("Cadastro").values == _GRID

    def test_everything_is_replaced_and_written_as_text(self):
        """Sem RAW o Google converte data, dinheiro e número de pedido."""
        # Given
        tab = FakeTab("Cadastro", [["velho"], ["a"], ["b"], ["c"], ["d"]])

        # When
        generator.fill(FakeSheet("Usada", tab), _GRID)

        # Then
        assert tab.values == _GRID
        assert tab.input_option == "RAW"
        assert tab.size[0] > len(_GRID) and tab.size[1] == 2


class TestDifferences:
    def test_filled_sheet_has_none(self):
        # Given
        sheet = FakeSheet("Nova", FakeTab("Página1"))
        generator.fill(sheet, _GRID)

        # When / Then
        assert generator.differences(sheet, _GRID) == []

    def test_changed_cell_and_extra_row_are_pointed_out(self):
        # Given
        sheet = FakeSheet(
            "Usada",
            FakeTab(
                "Cadastro", [_GRID[0], ["1,0", "01/01/2000"], _GRID[2], ["9,0", ""]]
            ),
        )

        # When / Then
        assert generator.differences(sheet, _GRID) == [
            "linha 2, data: esperado '07/12/2026', está '01/01/2000'",
            "linha 4, pedido: esperado '', está '9,0'",
        ]
