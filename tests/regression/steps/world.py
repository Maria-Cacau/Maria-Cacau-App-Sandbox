"""What the fake sheet says, for the phrases that describe the world (`Dado`) and for the values a screen is compared with.

The sheet is the one of the test environment (netmock/sheet.json, with the Meta payment dates moved to today). Nothing here
reads the app: a `Dado` that states data is checked against this, and a value the app shows is compared with what it says."""

import datetime

import netmock.session as session

FORMAT = '%d/%m/%Y'
WEEK = ('07/12/2026', '13/12/2026')  # the week of the fake orders that Produtos and Entregas phrases without a period talk about


def day(text: str) -> datetime.date:
    return datetime.datetime.strptime(text, FORMAT).date()


def orders() -> list[dict]:
    header, *rows = session.shifted_sheet()
    return [dict(zip(header, row, strict=False)) for row in rows]


def order(number: str) -> dict:
    found = [o for o in orders() if o['pedido'] == number]
    if len(found) != 1:
        raise AssertionError(f'a planilha falsa tem {len(found)} pedidos {number}, o cenário fala de um')
    return found[0]


def items(row: dict) -> list[tuple[str, int]]:
    return [(row[f'prod{n}'], int(row[f'q{n}'])) for n in range(1, 8) if row.get(f'prod{n}')]


def between(start: str, end: str) -> list[dict]:
    return [o for o in orders() if day(start) <= day(o['data']) <= day(end)]


def paid_days_ago(row: dict) -> int | None:
    paid = row['data 1ªpgto']
    return (session.today() - day(paid)).days if paid else None


def to_pay(row: dict) -> float:
    return float(row['quanto falta pagar?'].replace('.', '').replace(',', '.'))


def products(start: str, end: str) -> dict[str, int]:
    """Units of each product of the orders of the period; the same product written with other capitals is one."""
    total: dict[str, int] = {}
    names: dict[str, str] = {}
    for row in between(start, end):
        for name, quantity in items(row):
            key = names.setdefault(name.casefold(), name)
            total[key] = total.get(key, 0) + quantity
    return total


def meta_keys(row: dict) -> list[str]:
    """The fields Meta receives for an order: only what the sheet has (the zip code is what gives the state)."""
    first, _, last = ' '.join(row['nome comprador'].split()).partition(' ')
    found = {'country': True, 'em': row['email'], 'ph': row['tel'], 'fn': first, 'ln': last, 'zp': row['cep'], 'ct': row['cidade'], 'st': row['cep']}
    return sorted(key for key, value in found.items() if value)
