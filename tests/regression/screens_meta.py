"""Helpers shared by the scenario tests: how to reach and read the Meta screen."""

import datetime

import re

import reading
from screens import open_screen, paste_into

NOTICE = 'meta.notice.text'
NOTE = 'meta.note'
SEND = 'meta.send'


def open_meta(app) -> None:
    open_screen(app, 'meta', 'meta.search')


def notice(app) -> str | None:
    return app.text_of(NOTICE) if NOTICE in app.ids() else None


def note(app) -> str | None:
    return app.text_of(NOTE) if NOTE in app.ids() else None


def can_send(app) -> bool:
    return SEND in app.ids() and app.find(SEND).is_enabled()


def send_label(app) -> str | None:
    return app.text_of(SEND) if SEND in app.ids() else None


def search(app, number: str) -> None:
    """Types the order number and presses Buscar; waits until the situation shows the result (it changes unless the
    same text comes back, which needs no wait)."""
    before = notice(app)
    paste_into(app, 'meta.number.field', number)
    app.click('meta.search')
    if before is None:
        if not app.until(lambda: notice(app) is not None or 'Erro' in ' '.join(app.dialogs()), 20):
            raise RuntimeError(f'the search for {number} showed nothing')
    else:
        app.until(lambda: notice(app) != before, 4)
    app.until(lambda: app.find('meta.search').is_enabled(), 10)


def send(app, double: bool = False) -> None:
    before = notice(app)
    if double:
        element = app.find(SEND)
        if app.recorder:
            app.recorder.click(app.rect_of(SEND))
        element.double_click_input()
    else:
        app.click(SEND)
    if not app.until(lambda: notice(app) != before or SEND not in app.ids(), 40):
        raise RuntimeError('the situation did not change after Enviar')
    app.until(lambda: app.find('meta.search').is_enabled(), 15)


def short(day: datetime.date) -> str:
    """The date the Meta screen prints."""
    return day.strftime('%d/%m/%y')


DATE = r'\d{2}/\d{2}/\d{2}'  # the screen prints dates as dd/mm/yy


def date_mask(auto_id: str, required: bool = True):
    """A mask for the date a control prints, to hide only that and nothing else. The order's details are painted, so the
    date is found by OCR; a control that is not on the screen needs no mask, and a date that should be there but is not
    found is an error, not a silently unmasked image."""
    def mask(app):
        if auto_id not in app.ids():
            return None
        if auto_id == 'meta.notice' and not re.search(DATE, app.text_of('meta.notice.text')):
            return None
        found = reading.find_words(app, auto_id, DATE)
        if not found and required:
            raise RuntimeError(f'no date found in {auto_id} to mask')
        return found
    return mask


ORDER = (date_mask('meta.order'),)
NO_DATE_ORDER = (date_mask('meta.order', required=False),)
DATED = (date_mask('meta.order'), date_mask('meta.notice'))
