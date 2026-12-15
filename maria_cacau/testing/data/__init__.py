from maria_cacau.backend.data_source.sheet_mapper import SheetTabs

from ._header import HEADER
from ._meta_orders import (NUMBER_COMPLETE, NUMBER_EMAIL_ONLY, NUMBER_EXPIRED,
                           NUMBER_LAST_DAY, NUMBER_NO_CONTACT,
                           NUMBER_NO_PAYMENT_DATE, NUMBER_PHONE_ONLY,
                           NUMBER_SENT, NUMBER_ZERO_TOTAL, SENT_AT, meta_rows)
from ._orders import ROWS as _BASE_ROWS

SHEET_ID   = "planilha-de-teste"
SHEET_NAME = "Planilha de teste"
TAB        = SheetTabs.DATABASE


def rows() -> list[list[str]]:
    """As linhas da planilha de teste; as datas da Meta são de hoje, não do import."""
    return [*_BASE_ROWS, *meta_rows()]


__all__ = [
    'HEADER',
    'NUMBER_COMPLETE',
    'NUMBER_EMAIL_ONLY',
    'NUMBER_EXPIRED',
    'NUMBER_LAST_DAY',
    'NUMBER_NO_CONTACT',
    'NUMBER_NO_PAYMENT_DATE',
    'NUMBER_PHONE_ONLY',
    'NUMBER_SENT',
    'NUMBER_ZERO_TOTAL',
    'SENT_AT',
    'SHEET_ID',
    'SHEET_NAME',
    'TAB',
    'rows',
]
