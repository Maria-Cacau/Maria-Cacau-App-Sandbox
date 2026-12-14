"""Helpers shared by the scenario tests: how to reach and read the Meta screen."""

import datetime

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
