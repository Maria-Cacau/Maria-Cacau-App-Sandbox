"""Dublê da planilha: devolve as linhas dadas e guarda os argumentos de cada busca."""


class MockDataSource:
    """Mock: planilha que devolve as linhas dadas e guarda os argumentos de cada busca."""

    def __init__(
        self, rows: list[dict] | None = None, by_number: dict | None = None
    ) -> None:
        self.rows = rows or []
        self.by_number = by_number
        self.calls: list[tuple] = []

    def fetch_orders_by_period(self, start: str, end: str) -> list[dict]:
        self.calls.append(("period", start, end))
        return self.rows

    def fetch_orders_by_date(self, date: str) -> list[dict]:
        self.calls.append(("date", date))
        return self.rows

    def fetch_order_by_number(self, number: str) -> dict | None:
        self.calls.append(("number", number))
        return self.by_number
