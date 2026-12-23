"""Cliente gspread falso, no nível da aba: o `_SheetsViewModel`, o normalizador e os mappers
rodam de verdade em cima dele."""

import re
from copy import deepcopy

from gspread.exceptions import WorksheetNotFound
from gspread.utils import a1_to_rowcol

from ._faults import raise_pending, raise_pending_connect
from .data import HEADER, TAB, rows

_ROW_RANGE = re.compile(r"^(\d+):(\d+)$")


def _trim(row: list[str]) -> list[str]:
    """A API devolve cada linha sem as células vazias do final."""
    end = len(row)
    while end and row[end - 1] == "":
        end -= 1
    return row[:end]


class _FakeWorksheet:
    def __init__(self, grid: list[list[str]]) -> None:
        self._grid = grid

    def row_values(self, row: int) -> list[str]:
        raise_pending()
        return _trim(self._grid[row - 1]) if row <= len(self._grid) else []

    def col_values(self, col: int) -> list[str]:
        raise_pending()
        values = [row[col - 1] if col <= len(row) else "" for row in self._grid]
        return _trim(values)

    def batch_get(self, ranges: list[str]) -> list[list[list[str]]]:
        raise_pending()
        return [self._get(a1) for a1 in ranges]

    def batch_update(self, updates: list[dict]) -> None:
        for update in updates:
            row, col = a1_to_rowcol(update["range"])
            self._set(row, col, update["values"][0][0])

    def _get(self, a1: str) -> list[list[str]]:
        match = _ROW_RANGE.match(a1)
        if match:
            first, last = int(match.group(1)), int(match.group(2))
            rows = [self.row_values(r) for r in range(first, last + 1)]
        else:
            row, col = a1_to_rowcol(a1)
            cell = (
                self._grid[row - 1][col - 1]
                if row <= len(self._grid) and col <= len(self._grid[row - 1])
                else ""
            )
            rows = [_trim([cell])]
        while rows and not rows[-1]:
            rows.pop()
        return rows

    def _set(self, row: int, col: int, value: str) -> None:
        while len(self._grid) < row:
            self._grid.append([])
        cells = self._grid[row - 1]
        cells.extend([""] * (col - len(cells)))
        cells[col - 1] = value


class _FakeSpreadsheet:
    def __init__(self, worksheets: dict[str, _FakeWorksheet]) -> None:
        self._worksheets = worksheets

    def worksheet(self, title: str) -> _FakeWorksheet:
        if title not in self._worksheets:
            raise WorksheetNotFound(title)
        return self._worksheets[title]


class _FakeClient:
    """Cada instância guarda a própria cópia dos dados: o que o teste grava vale só até a
    reconexão ou a saída."""

    def __init__(self) -> None:
        grid = [list(HEADER), *deepcopy(rows())]
        self._spreadsheet = _FakeSpreadsheet({TAB: _FakeWorksheet(grid)})

    def open_by_key(self, key: str) -> _FakeSpreadsheet:
        return self._spreadsheet


def create_sheets_client() -> _FakeClient:
    raise_pending_connect()
    return _FakeClient()
