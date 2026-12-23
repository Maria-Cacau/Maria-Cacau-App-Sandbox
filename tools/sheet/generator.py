"""Preenche a aba Cadastro de uma planilha de teste e confere se ela está no estado inicial."""

import gspread

from maria_cacau_backend.data_source.sheet_mapper import SheetTabs

_SPARE_ROWS = 10


def _tab(sheet: gspread.Spreadsheet) -> gspread.Worksheet:
    """A aba Cadastro; numa planilha recém-criada, a única aba, vazia, é renomeada."""
    tabs = {tab.title: tab for tab in sheet.worksheets()}
    if SheetTabs.DATABASE in tabs:
        return tabs[SheetTabs.DATABASE]
    only = next(iter(tabs.values()))
    if len(tabs) == 1 and not only.get_all_values():
        only.update_title(SheetTabs.DATABASE)
        return only
    return sheet.add_worksheet(SheetTabs.DATABASE, rows=1, cols=1)


def fill(sheet: gspread.Spreadsheet, grid: list[list[str]]) -> int:
    """Troca tudo pelo conteúdo de `grid` e devolve quantos pedidos escreveu. Os valores vão como texto (RAW), para
    o Google não converter data, dinheiro e número de pedido."""
    tab = _tab(sheet)
    tab.resize(rows=len(grid) + _SPARE_ROWS, cols=len(grid[0]))
    tab.clear()
    tab.update(grid, "A1", value_input_option="RAW")
    tab.freeze(rows=1)
    return len(grid) - 1


def differences(sheet: gspread.Spreadsheet, grid: list[list[str]]) -> list[str]:
    """O que está diferente do estado inicial, uma linha por célula; vazio quando está igual."""
    found = sheet.worksheet(SheetTabs.DATABASE).get_all_values()
    header, problems = grid[0], []
    for index in range(max(len(grid), len(found))):
        expected = grid[index] if index < len(grid) else []
        actual = found[index] if index < len(found) else []
        for column in range(max(len(expected), len(actual))):
            wanted, value = (
                line[column] if column < len(line) else ""
                for line in (expected, actual)
            )
            if wanted != value:
                title = (
                    header[column] if column < len(header) else f"coluna {column + 1}"
                )
                problems.append(
                    f"linha {index + 1}, {title}: esperado {wanted!r}, está {value!r}"
                )
    return problems
