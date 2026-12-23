"""Planilha do Google em memória, com o que o gerador da planilha de teste usa do gspread. Como na de verdade,
escrever não apaga o que sobra embaixo."""


class FakeTab:
    def __init__(self, title: str, values: list[list[str]] | None = None) -> None:
        self.title = title
        self.values = values or []
        self.size: tuple[int, int] | None = None
        self.input_option: str | None = None

    def update_title(self, title: str) -> None:
        self.title = title

    def resize(self, rows: int, cols: int) -> None:
        self.size = (rows, cols)

    def clear(self) -> None:
        self.values = []

    def update(
        self, grid: list[list[str]], start: str, value_input_option: str
    ) -> None:
        assert start == "A1"
        self.values = [*(list(row) for row in grid), *self.values[len(grid) :]]
        self.input_option = value_input_option

    def freeze(self, rows: int) -> None: ...

    def get_all_values(self) -> list[list[str]]:
        return self.values


class FakeSheet:
    def __init__(self, title: str, *tabs: FakeTab) -> None:
        self.title = title
        self.tabs = list(tabs)

    def worksheets(self) -> list[FakeTab]:
        return list(self.tabs)

    def worksheet(self, title: str) -> FakeTab:
        return next(tab for tab in self.tabs if tab.title == title)

    def add_worksheet(self, title: str, rows: int, cols: int) -> FakeTab:
        self.tabs.append(FakeTab(title))
        return self.tabs[-1]


class FakeClient:
    """Abre qualquer id com a planilha de mesmo id em `sheets`."""

    def __init__(self, sheets: dict[str, FakeSheet]) -> None:
        self.sheets = sheets

    def open_by_key(self, key: str) -> FakeSheet:
        return self.sheets[key]
