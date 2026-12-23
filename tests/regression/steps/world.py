"""What the fake sheet says, for the phrases that describe the world (`Dado`) and for the values a screen is compared with.

The sheet is the one of the test environment (netmock/sheet.json, with the Meta payment dates moved to today). Nothing here
reads the app: a `Dado` that states data is checked against this, and a value the app shows is compared with what it says."""

import datetime
import re

import netmock.session as session

FORMAT = '%d/%m/%Y'
WEEK = ('07/12/2026', '13/12/2026')  # the week of the fake orders that a phrase with no period of its own consults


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


def order_products(row: dict) -> list[tuple[str, int]]:
    """The products of an order as the app counts them: the slots plus the items of "Outro Espec." ("5 Trufa // 3 Pirulito"),
    which are added to a product of the same name (any capitals) or listed as a new one; a cell that is not "<quantity> <name>" is ignored."""
    found = [[name, quantity] for name, quantity in items(row)]
    for piece in re.split(r'\s*//\s*', (row.get('outro espec.') or '').strip()):
        item = re.match(r'(\d+)\s+(.+)', piece.strip())
        if item:
            name = item.group(2).strip()
            same = next((p for p in found if p[0].lower() == name.lower()), None)
            if same:
                same[1] += int(item.group(1))
            else:
                found.append([name, int(item.group(1))])
    return [(name, quantity) for name, quantity in found]


def totals(rows: list[dict]) -> dict[str, int]:
    """Units of each product of the orders; the same product written with other capitals is one."""
    total: dict[str, int] = {}
    names: dict[str, str] = {}
    for row in rows:
        for name, quantity in order_products(row):
            key = names.setdefault(name.casefold(), name)
            total[key] = total.get(key, 0) + quantity
    return total


def products(start: str, end: str) -> dict[str, int]:
    return totals(between(start, end))


def meta_keys(row: dict) -> list[str]:
    """The fields Meta receives for an order: only what the sheet has (the zip code is what gives the state)."""
    first, _, last = ' '.join(row['nome comprador'].split()).partition(' ')
    found = {'country': True, 'em': row['email'], 'ph': row['tel'], 'fn': first, 'ln': last, 'zp': row['cep'], 'ct': row['cidade'], 'st': row['cep']}
    return sorted(key for key, value in found.items() if value)
