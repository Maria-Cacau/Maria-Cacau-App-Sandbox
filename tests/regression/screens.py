"""Helpers the phrases use: how to reach and read the Produtos screen through UI Automation. pywinauto is imported where it is
used, so the Scenarios job can import the phrases on Linux."""

import os
import pathlib
import re
import subprocess
import tempfile

DATES = ('products.date_start.field', 'products.date_end.field')


def status(app) -> str:
    return app.text_of('status_bar.text')


def current_screen(app) -> str:
    """The screen that is open, read from the controls on it."""
    ids = app.ids()
    return next((name for name, marker in (('products', 'products.query'), ('deliveries', 'deliveries.query'), ('meta', 'meta.search'), ('settings', 'settings.connect')) if marker in ids), '')


def open_products(app) -> None:
    app.click('sidebar.item.products')
    if not app.screen_ids('products'):
        raise RuntimeError('the Produtos screen did not show its controls')


def set_period(app, start: str, end: str) -> dict:
    """Sets both dates; each set_date returns what the field shows after the paste."""
    return {'date_start': app.set_date(DATES[0], start), 'date_end': app.set_date(DATES[1], end)}


def query(app) -> None:
    app.click('products.query')
    if not app.until(lambda: 'products.empty_state' not in app.ids(), 30):
        raise RuntimeError('the empty state did not go away after Consultar')
    app.until(lambda: app.text_of('products.stat_orders.value').isdigit(), 10)


def cards(app) -> dict:
    return {'orders': int(app.text_of('products.stat_orders.value')), 'items': int(app.text_of('products.stat_items.value')),
            'products': int(app.text_of('products.stat_unique.value'))}


def table_rows(app) -> dict[str, int]:
    """Product name -> units, from the cells of the summary table (cells come as name, total, name, total, ...)."""
    cells = [e.window_text() for e in app.find('products.table.table').descendants(control_type='DataItem')]
    return {name: int(re.match(r'\d+', total).group(0)) for name, total in zip(cells[0::2], cells[1::2])}


def total_geral(app) -> dict:
    """The footer row "Total geral" is painted without a UI Automation text, so the total is the sum of the rows read,
    required to equal the "itens a expedir" card; the footer pixels are covered by the reference image."""
    total = sum(table_rows(app).values())
    if total != cards(app)['items']:
        raise RuntimeError(f'rows add up to {total} but the items card says {cards(app)["items"]}')
    return {'total': total}


# ── shared by every screen ─────────────────────────────────────────────────────────────────────────────────────

FILES = pathlib.Path(os.environ.get('RUNNER_TEMP', tempfile.gettempdir())) / 'mc-regression'
FILE_NAME_FIELDS = ('1001', '1148')  # the "File name" edit of the Save and of the Open dialog


def open_screen(app, name: str, marker: str) -> None:
    """Opens a sidebar screen and waits until a control of it is in the tree."""
    app.click(f'sidebar.item.{name}')
    if not app.until(lambda: marker in app.ids(), 15):
        raise RuntimeError(f'the {name} screen did not show {marker}')


def click_ring(app, element) -> None:
    """The ring of the GIF for a control that has no automation id of its own."""
    if app.recorder:
        left, top, _, _ = app.bounds()
        r = element.rectangle()
        app.recorder.click([r.left - left, r.top - top, r.right - left, r.bottom - top])


def click_named(app, title: str, control_type: str) -> None:
    element = app.window.child_window(title=title, control_type=control_type)
    element.wait('exists', timeout=15)
    click_ring(app, element)
    element.click_input()


def click_point(app, x: int, y: int) -> None:
    """Clicks a point of the screen; for a control the tree does not list (the buttons inside a table row)."""
    from pywinauto import mouse
    if app.recorder:
        left, top, _, _ = app.bounds()
        app.recorder.click([x - left - 6, y - top - 6, x - left + 6, y - top + 6])
    mouse.click(coords=(x, y))


def paste_into(app, auto_id: str, text: str) -> None:
    """Replaces the text of an edit by pasting it (typing would trip over the field's own key handling)."""
    from pywinauto import keyboard
    subprocess.run(['clip'], input=text.encode('ascii'), check=True)
    app.click(auto_id)
    keyboard.send_keys('^a^v')


def clipboard_text() -> str:
    from pywinauto import clipboard
    return clipboard.GetData().replace('\r\n', '\n')


def clear_clipboard() -> None:
    subprocess.run(['clip'], input=b'', check=True)


def copied(app, button: str) -> str:
    """Clicks a Copiar button and returns what it put on the clipboard."""
    clear_clipboard()
    app.click(button)
    if not app.until(lambda: clipboard_text(), 5):
        raise RuntimeError(f'{button} put nothing on the clipboard')
    return clipboard_text()


def choose_file(app, path: pathlib.Path, accept: str = '1') -> None:
    """Answers the Windows file dialog the app opened: types the path in "File name" and presses its default button."""
    from pywinauto import keyboard
    dialog = app.window.child_window(control_type='Window', found_index=0)
    dialog.wait('exists', timeout=20)
    name = next(f for f in FILE_NAME_FIELDS if dialog.child_window(auto_id=f, control_type='Edit').exists())
    field = dialog.child_window(auto_id=name, control_type='Edit')
    subprocess.run(['clip'], input=str(path).encode('ascii'), check=True)
    field.click_input()
    keyboard.send_keys('^a^v')
    if field.get_value() != str(path):
        raise RuntimeError(f'the file dialog shows {field.get_value()!r} instead of {str(path)!r}')
    button = dialog.child_window(auto_id=accept, control_type='Button')
    click_ring(app, button)
    button.click_input()


def dialog_texts(app) -> list[str]:
    return [t for d in app.dialogs() for t in d.split(' | ')]


def wait_dialog(app, text: str, seconds: float = 20) -> list[str]:
    """The dialog that shows `text`, as the list of its texts; fails if it never opens."""
    if not app.until(lambda: any(text in d for d in app.dialogs()), seconds):
        raise RuntimeError(f'no dialog showed {text!r}; open dialogs: {app.dialogs()}')
    return next(d for d in app.dialogs() if text in d).split(' | ')


def press_in_dialog(app, button: str) -> None:
    """Presses a button of the app's own dialog (confirmation or error) and waits for it to go."""
    dialog = app.window.child_window(control_type='Window', found_index=0)
    dialog.wait('exists', timeout=15)
    element = dialog.child_window(title=button, control_type='Button')
    click_ring(app, element)
    element.click_input()
    app.until(lambda: not app.dialogs(), 15)


# ── Produtos: tabs, groups, copy and save ──────────────────────────────────────────────────────────────────

_DAY_SUMMARY = re.compile(r'(\d+) pedido\(s\) · ([\d.]+) itens')


def open_tab(app, name: str, marker: str) -> None:
    click_named(app, name, 'TabItem')
    if not app.until(lambda: any(i.startswith(marker) for i in app.ids()), 15):
        raise RuntimeError(f'the {name} tab did not show its groups')


def day_groups(app) -> dict[str, tuple[int, int]]:
    """Date -> (orders, items), from the title and subtitle of each day of the Por Dia tab."""
    found = {}
    for title in app.elements('products.day.'):
        auto_id = title.element_info.automation_id
        if auto_id.endswith('.title'):
            subtitle = app.text_of(auto_id.removesuffix('.title') + '.subtitle')
            orders, items = _DAY_SUMMARY.fullmatch(subtitle).groups()
            found[title.window_text()] = (int(orders), int(items.replace('.', '')))
    return found


def order_groups(app) -> dict[str, dict]:
    """Order number -> {delivery, phone, units} for each order of the Por Pedido tab."""
    found = {}
    for title in app.elements('products.order.'):
        auto_id = title.element_info.automation_id
        if auto_id.endswith('.title'):
            group = auto_id.removesuffix('.title')
            cells = [e.window_text() for e in app.find(f'{group}.table').descendants(control_type='DataItem')]
            found[title.window_text().removeprefix('#')] = {
                'delivery': next(t.window_text() for t in app.find(f'{group}.subtitle').descendants() if t.window_text()),
                'phone': app.text_of(f'{group}.trailing'),
                'units': {name: int(qty) for qty, name in zip(cells[0::2], cells[1::2])}}
    return found
