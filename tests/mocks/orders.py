"""Pedido de teste: um pedido válido do backend (dict da planilha)."""

from maria_cacau_backend.data_source import PaymentCols, SheetCols


def sheet_order(payment_date: str = "05/03/2031", **cells: str) -> dict[str, str]:
    """Mock: pedido do backend pronto para enviar; `cells` sobrepõe colunas pelo nome da coluna."""
    return {
        SheetCols.CUSTOMER_PHONE: "11 90000-0001",
        SheetCols.CUSTOMER_EMAIL: "cliente@example.com",
        SheetCols.TOTAL: "25,00",
        PaymentCols.DATE.slot(1): payment_date,
        **cells,
    }
