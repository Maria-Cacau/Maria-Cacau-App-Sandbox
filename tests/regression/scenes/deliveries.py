"""Helpers the phrases use: how to reach and read the Entregas screen."""

import re

from scenes import reading
from scenes.common import copied, open_screen

DATE = 'deliveries.date.field'
EMPTY = 'deliveries.empty_state'
NO_PENDING = 'deliveries.no_pendent'


def open_deliveries(app) -> None:
    open_screen(app, 'deliveries', 'deliveries.query')


def consult(app) -> None:
    """Clicks Consultar and waits for the cards."""
    app.click('deliveries.query')
    if not app.until(lambda: EMPTY not in app.ids() and app.text_of('deliveries.stat_total.value').isdigit(), 30):
        raise RuntimeError('the Entregas result did not appear after Consultar')


def query_day(app, day: str) -> str:
    """Sets the date, consults; returns the date the field shows."""
    shown = app.set_date(DATE, day)
    consult(app)
    return shown


def cards(app) -> dict:
    return {'total': int(app.text_of('deliveries.stat_total.value')), 'pending': int(app.text_of('deliveries.stat_pendent.value')),
            'carriers': int(app.text_of('deliveries.stat_carriers.value'))}


def pending_rows(app, carrier: bool = False) -> list[dict]:
    """The rows of the pending-payments table. The carrier column is a badge the tree does not list: with `carrier`
    each row also gets what OCR reads inside the badge's cell (slow, so only when the scenario asks for it)."""
    cells = app.find('deliveries.table.table').descendants(control_type='DataItem')
    left, top, _, _ = app.bounds()
    rows = []
    for order, name, badge, phone, value in zip(cells[0::5], cells[1::5], cells[2::5], cells[3::5], cells[4::5]):  # five cells a row, the carrier's has no text
        row = {'order': order.window_text(), 'name': name.window_text(), 'phone': phone.window_text(), 'value': value.window_text()}
        if carrier:
            r = badge.rectangle()
            seen = ' '.join(reading.ocr_rows(reading.crop(app, [r.left - left, r.top - top, r.right - left, r.bottom - top])))
            row['carrier'] = (re.findall(r'[^\W\d_]+', seen) or [''])[-1]  # the badge draws a dot before the name
        rows.append(row)
    return rows


def chart(app) -> dict[str, int]:
    """Carrier -> orders, the bars of the chart: each row of the painted chart is a label on the left and a count on the right
    (the bars between them are left out of the capture the OCR reads)."""
    pairs = reading.read_label_count_pairs(app, 'deliveries.chart')
    if not all(count.isdigit() for _, count in pairs):
        raise RuntimeError(f'cannot read a count from the chart rows {pairs}')
    return {label: int(count) for label, count in pairs}


def copy_report(app) -> str:
    return copied(app, 'deliveries.copy')
