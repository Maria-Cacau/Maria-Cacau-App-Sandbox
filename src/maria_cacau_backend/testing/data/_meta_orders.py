"""Pedidos do ambiente de teste para a tela da Meta. A data do 1º pagamento é relativa a hoje, no
fuso do app, porque a janela de envio é contada em dias; a entrega fica longe dos períodos que os
testes de Produtos e Entregas consultam."""

from datetime import datetime, timedelta

from maria_cacau_backend.data_source.sheet_mapper import PaymentCols, SheetCols
from maria_cacau_backend.utils import TIMEZONE, DateFormat

from ._orders import _Item, _Order, _row

_DELIVERY_DATE = "20/03/2030"
_ITEM = _Item("Pirulito", 10, 2.50)

NUMBER_COMPLETE = "91001,0"
NUMBER_SENT = "91002,0"
NUMBER_LAST_DAY = "91003,0"
NUMBER_EXPIRED = "91004,0"
NUMBER_NO_PAYMENT_DATE = "91005,0"
NUMBER_NO_CONTACT = "91006,0"
NUMBER_PHONE_ONLY = "91007,0"
NUMBER_EMAIL_ONLY = "91008,0"
NUMBER_ZERO_TOTAL = "91009,0"
SENT_AT = "05/12/2026"


def _paid(days_ago: int) -> str:
    day = datetime.now(TIMEZONE).date() - timedelta(days=days_ago)
    return day.strftime(DateFormat.BR_FULL)


def _meta_order(
    number: str, cells: dict[str, str] | None = None, item: _Item = _ITEM
) -> _Order:
    return _Order(
        number,
        1,
        _DELIVERY_DATE,
        "Motoboy",
        (item,),
        0.0,
        25.0,
        cells={PaymentCols.DATE.slot(1): _paid(0), **(cells or {})},
    )


def _orders() -> tuple[_Order, ...]:
    """Os pedidos com as datas contadas a partir de hoje, a cada chamada: um processo que atravessa a
    meia-noite não pode ficar com o "pago há 7 dias" de ontem."""
    return (
        _meta_order(NUMBER_COMPLETE),
        _meta_order(
            NUMBER_SENT,
            {SheetCols.META_STATUS: "Enviado", SheetCols.META_SENT: SENT_AT},
        ),
        _meta_order(NUMBER_LAST_DAY, {PaymentCols.DATE.slot(1): _paid(7)}),
        _meta_order(NUMBER_EXPIRED, {PaymentCols.DATE.slot(1): _paid(8)}),
        _meta_order(NUMBER_NO_PAYMENT_DATE, {PaymentCols.DATE.slot(1): ""}),
        _meta_order(
            NUMBER_NO_CONTACT,
            {SheetCols.CUSTOMER_PHONE: "", SheetCols.CUSTOMER_EMAIL: ""},
        ),
        _meta_order(
            NUMBER_PHONE_ONLY,
            {
                SheetCols.CUSTOMER_NAME: "Cliente",
                SheetCols.CUSTOMER_EMAIL: "",
                SheetCols.ADDRESS_ZIP: "",
                SheetCols.ADDRESS_CITY: "",
            },
        ),
        _meta_order(NUMBER_EMAIL_ONLY, {SheetCols.CUSTOMER_PHONE: ""}),
        _meta_order(NUMBER_ZERO_TOTAL, item=_Item("Pirulito", 10, 0.0)),
    )


def meta_rows() -> list[list[str]]:
    """As linhas da planilha falsa com as datas de hoje."""
    return [_row(order) for order in _orders()]
