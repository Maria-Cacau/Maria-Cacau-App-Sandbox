"""Planilha falsa editável pelo teste: a grade é pública, então o teste insere coluna ou linha
como o usuário faria com o app aberto."""

from maria_cacau.testing._sheets import _FakeClient, _FakeWorksheet


class FailingWriteWorksheet(_FakeWorksheet):
    """Spy: a gravação levanta `error`, como o gspread faz quando a API recusa."""

    def __init__(self, grid: list[list[str]], error: Exception) -> None:
        super().__init__(grid)
        self._error = error

    def batch_update(self, updates: list[dict]) -> None:
        raise self._error


class SheetBuilder:
    """Mock: aba "Cadastro" de `grid` (primeira linha = título das colunas) e o client que a abre."""

    def __init__(self, grid: list[list[str]], write_error: Exception | None = None) -> None:
        self.grid = grid
        self.client = _FakeClient()
        worksheet = FailingWriteWorksheet(grid, write_error) if write_error else _FakeWorksheet(grid)
        self.client._spreadsheet._worksheets = {"Cadastro": worksheet}

    def insert_column(self, index: int, title: str, value: str = "") -> None:
        """Insere a coluna na posição `index` (0-based) de todas as linhas, como o menu do Sheets."""
        for position, row in enumerate(self.grid):
            row.extend([""] * (index - len(row)))
            row.insert(index, title if position == 0 else value)

    def insert_row(self, index: int, cells: list[str]) -> None:
        self.grid.insert(index, cells)

    def delete_row(self, index: int) -> None:
        del self.grid[index]
