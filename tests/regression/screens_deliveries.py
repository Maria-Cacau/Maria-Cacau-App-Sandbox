"""Helpers shared by the scenario tests: how to reach and read the Entregas screen."""

import re

import reading
from screens import copied, open_screen

DATE = 'deliveries.date.field'
EMPTY = 'deliveries.empty_state'
NO_PENDING = 'deliveries.no_pendent'


def open_deliveries(app) -> None:
    open_screen(app, 'deliveries', 'deliveries.query')


def query_day(app, day: str) -> str:
    """Sets the date, clicks Consultar and waits for the cards; returns the date the field shows."""
    shown = app.set_date(DATE, day)
    app.click('deliveries.query')
    if not app.until(lambda: EMPTY not in app.ids() and app.text_of('deliveries.stat_total.value').isdigit(), 30):
        raise RuntimeError('the Entregas result did not appear after Consultar')
    return shown


def cards(app) -> dict:
    return {'total': int(app.text_of('deliveries.stat_total.value')), 'pending': int(app.text_of('deliveries.stat_pendent.value')),
            'carriers': int(app.text_of('deliveries.stat_carriers.value'))}


def pending_rows(app, carrier: bool = False) -> list[dict]:
    """The rows of the pending-payments table. The carrier column is a badge the tree does not list: with `carrier`
    each row also gets what OCR reads inside the badge's cell (slow, so only when the scenario asks for it)."""
    table = app.find('deliveries.table.table')
    cells = table.descendants(control_type='DataItem')
    headers = {h.window_text(): h.rectangle() for h in table.descendants(control_type='Header')}
    column = headers['TRANSPORTADORA']
    rows = []
    for order, name, phone, value in zip(cells[0::4], cells[1::4], cells[2::4], cells[3::4]):
        row = {'order': order.window_text(), 'name': name.window_text(), 'phone': phone.window_text(), 'value': value.window_text()}
        if carrier:
            r = order.rectangle()
            left, top, _, _ = app.bounds()
            row['carrier'] = ' '.join(reading.ocr_rows(reading.crop(app, [column.left - left, r.top - top, column.right - left, r.bottom - top]))).strip()
        rows.append(row)
    return rows


def chart(app) -> dict[str, int]:
    """Carrier -> orders, the bars of the chart: each row of the painted chart is a label on the left and a count on the right."""
    found = {}
    for row in reading.read_rows(app, 'deliveries.chart'):
        match = re.fullmatch(r'(.+?)\s+(\d+)', row.strip())
        if not match:
            raise RuntimeError(f'cannot read a bar from the chart row {row!r}')
        found[match.group(1)] = int(match.group(2))
    return found


def copy_report(app) -> str:
    return copied(app, 'deliveries.copy')
