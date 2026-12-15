"""Cabeçalho da aba Cadastro, montado a partir dos enums que o app usa para ler a planilha."""

from maria_cacau.backend.data_source.sheet_mapper import (PAYMENT_SLOTS,
                                                          PRODUCT_SLOTS,
                                                          PaymentCols,
                                                          ProductCols,
                                                          SheetCols)

HEADER: list[str] = [
    *(str(col) for col in SheetCols),
    *(col.slot(n) for n in range(1, PRODUCT_SLOTS + 1) for col in ProductCols),
    *(col.slot(n) for n in range(1, PAYMENT_SLOTS + 1) for col in PaymentCols),
]
