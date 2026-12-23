"""Pedidos fixos do ambiente de teste, no formato de texto brasileiro que a planilha usa."""

from dataclasses import dataclass, field

from maria_cacau_backend.data_source.sheet_mapper import (
    PaymentCols,
    ProductCols,
    SheetCols,
)

from ._header import HEADER


@dataclass(frozen=True)
class _Item:
    name: str
    qty: int
    price: float


@dataclass(frozen=True)
class _Order:
    number: str
    customer: int
    date: str
    delivery: str
    items: tuple[_Item, ...]
    shipping: float
    paid: float
    note: str = ""
    cells: dict[str, str] = field(default_factory=dict)


_ORDINALS = {1: "Um", 2: "Dois", 3: "Três", 4: "Quatro"}

_PIRULITO = 2.50
_TRUFA = 4.00
_BOMBOM = 3.00
_PAO_DE_MEL = 6.50
_BROWNIE = 8.00


def _money(value: float) -> str:
    return f"{value:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _row(order: _Order) -> list[str]:
    subtotal = sum(i.qty * i.price for i in order.items)
    total = subtotal + order.shipping
    n = order.customer
    cells: dict[str, str] = {
        SheetCols.ORDER: order.number,
        SheetCols.SOURCE: "Instagram",
        SheetCols.CUSTOMER_NAME: f"Cliente {_ORDINALS[n]}",
        SheetCols.CUSTOMER_RELATIONSHIP: "Amigo",
        SheetCols.CUSTOMER_PHONE: f"11 90000-000{n}",
        SheetCols.CUSTOMER_EMAIL: f"cliente{n}@example.com",
        SheetCols.RECEIVER_NAME: f"Presenteado {_ORDINALS[n]}",
        SheetCols.EVENT_TYPE: "-",
        SheetCols.DISCOUNT: "0,00",
        SheetCols.SHIPPING: _money(order.shipping),
        SheetCols.TOTAL: _money(total),
        SheetCols.AMOUNT_PENDENT: _money(total - order.paid),
        SheetCols.PAY_ON_PICKUP: "0",
        SheetCols.DELIVERY_DATE: order.date,
        SheetCols.DELIVERY_TYPE: order.delivery,
        SheetCols.DELIVERY_RECEIVER_NAME: f"Presenteado {_ORDINALS[n]}",
    }
    if order.delivery != "Retirada":
        cells |= {
            SheetCols.ADDRESS_STREET: f"Rua Exemplo, {n}00",
            SheetCols.ADDRESS_NEIGHBORHOOD: "Bairro Teste",
            SheetCols.ADDRESS_CITY: "Cidade Exemplo",
            SheetCols.ADDRESS_ZIP: "01000-000",
        }
    for slot, item in enumerate(order.items, start=1):
        cells |= {
            ProductCols.NAME.slot(slot): item.name,
            ProductCols.QTY.slot(slot): str(item.qty),
            ProductCols.PRICE.slot(slot): _money(item.price),
            ProductCols.TOTAL.slot(slot): _money(item.qty * item.price),
        }
    if order.note:
        cells[SheetCols.PRODUCTS_NOTE] = order.note
    cells |= {
        PaymentCols.DATE.slot(1): "01/12/2026",
        PaymentCols.AMOUNT.slot(1): _money(order.paid),
        PaymentCols.TYPE.slot(1): "Pix",
        PaymentCols.CONFIRMED.slot(1): "1",
    }
    cells |= order.cells
    return [cells.get(col, "") for col in HEADER]


_ORDERS = (
    _Order(
        "90001,0",
        1,
        "07/12/2026",
        "Retirada",
        (_Item("Pirulito", 20, _PIRULITO), _Item("Trufa", 10, _TRUFA)),
        0.0,
        90.0,
    ),
    _Order(
        "90002,0",
        2,
        "08/12/2026",
        "Motoboy",
        (_Item("Pirulito", 5, _PIRULITO), _Item("Bombom", 30, _BOMBOM)),
        15.0,
        67.5,
    ),
    _Order(
        "90003,0", 3, "08/12/2026", "Correio", (_Item("Trufa", 15, _TRUFA),), 25.0, 85.0
    ),
    _Order(
        "90004,0",
        4,
        "15/12/2026",
        "Motoboy",
        (_Item("Pão de Mel", 12, _PAO_DE_MEL),),
        15.0,
        13.0,
    ),
    _Order(
        "90005,0",
        1,
        "21/12/2026",
        "Retirada",
        (_Item("Pirulito", 20, _PIRULITO), _Item("Trufa", 10, _TRUFA)),
        0.0,
        90.0,
        "5 Trufa // 3 Pirulito",
    ),
    _Order(
        "90006,0",
        2,
        "28/12/2026",
        "Motoboy",
        (_Item("Brownie", 5, _BROWNIE),),
        15.0,
        40.0,
    ),
    _Order(
        "90007,0",
        3,
        "29/12/2026",
        "Correio",
        (_Item("brownie", 3, _BROWNIE),),
        25.0,
        40.0,
    ),
    _Order(
        "90008,0",
        4,
        "04/01/2027",
        "Retirada",
        (_Item("Pirulito", 20, _PIRULITO),),
        0.0,
        50.0,
    ),
    _Order(
        "90009,0",
        1,
        "05/01/2027",
        "Motoboy",
        (_Item("Pirulitos", 5, _PIRULITO),),
        15.0,
        27.5,
    ),
    _Order(
        "90010,0",
        1,
        "11/01/2027",
        "Retirada",
        (_Item("Pirulito", 10, _PIRULITO),),
        0.0,
        25.0,
    ),
    _Order(
        "90011,0",
        2,
        "11/01/2027",
        "Retirada",
        (_Item("Pirulito", 10, _PIRULITO),),
        0.0,
        45.0,
    ),
    _Order(
        "90012,0", 3, "11/01/2027", "Motoboy", (_Item("Trufa", 20, _TRUFA),), 0.0, 0.0
    ),
    _Order(
        "90013,0",
        4,
        "11/01/2027",
        "Sedex",
        (_Item("Pirulito", 10, _PIRULITO),),
        0.0,
        24.99,
    ),
    _Order(
        "90014,0", 1, "11/01/2027", "Sedex", (_Item("Bombom", 10, _BOMBOM),), 0.0, 30.0
    ),
)

ROWS: list[list[str]] = [_row(order) for order in _ORDERS]
