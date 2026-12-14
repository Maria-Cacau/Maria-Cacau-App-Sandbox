"""Helpers shared by the scenario tests: how to reach and read Configurações.

The sheets table lists names and ids to UI Automation, but its badge and its buttons are not in the tree, so the
"Em uso" mark and the state of Usar come from the pixels of the row and the buttons are clicked by position."""

import json
import pathlib

from pywinauto import keyboard

import psutil

import reading
from netmock import SIMULATION
from screens import FILES, choose_file, click_point, open_screen, paste_into, press_in_dialog, wait_dialog

STATUS = 'status_bar.text'
SETTINGS_MASK = ('updates.details',)  # the version, branch, commit and build date change with every build
BUTTON_OFFSETS = {'use': 260, 'rename': 169, 'remove': 61}  # centre of each button, counted from the right edge of the Ações cell
ACCOUNT = 'store@example.com'
SHEET_ID, SHEET_NAME = 'planilha-de-teste', 'Planilha de teste'
OTHER_ID, OTHER_NAME = 'outra-planilha', 'Outra planilha'


def link(sheet_id: str) -> str:
    return f'https://example.com/spreadsheets/d/{sheet_id}/edit'


def open_settings(app) -> None:
    open_screen(app, 'settings', 'settings.connect')  # the table is absent while no sheet is saved


def status(app) -> str:
    return ' '.join(app.text_of(STATUS).split())


def rows(app) -> list[dict]:
    """Each saved sheet: name, id, whether the row shows the "Em uso" badge, whether its Usar button looks enabled, and its geometry."""
    if 'settings.table.table' not in app.ids():
        return []  # no sheet saved: the table gives way to an empty state
    cells = app.find('settings.table.table').descendants(control_type='DataItem')
    left, top, _, _ = app.bounds()
    found = []
    for name, sheet_id, situation, actions in zip(cells[0::4], cells[1::4], cells[2::4], cells[3::4]):
        s, a = situation.rectangle(), actions.rectangle()
        in_use_rect = [s.left - left, s.top - top, s.right - left, s.bottom - top]
        use_x = a.right - BUTTON_OFFSETS['use']
        use_rect = [use_x - 30 - left, a.top - top + 8, use_x + 30 - left, a.bottom - top - 8]
        found.append({'name': name.window_text(), 'id': sheet_id.window_text(), 'in_use': reading.has_badge(app, in_use_rect),
                      'can_use': not reading.text_is_muted(app, use_rect), 'actions': a})
    return found


def sheet_summary(app) -> list[tuple]:
    return [(r['name'], r['id'], r['in_use']) for r in rows(app)]


def row_button(app, name: str, button: str) -> None:
    row = next(r for r in rows(app) if r['name'] == name)
    a = row['actions']
    click_point(app, a.right - BUTTON_OFFSETS[button], (a.top + a.bottom) // 2)


def wait_row(app, name: str, present: bool = True) -> None:
    if not app.until(lambda: any(r['name'] == name for r in rows(app)) == present, 20):
        raise RuntimeError(f'the sheet {name!r} did not {"appear in" if present else "leave"} the table')


def connect(app, sheet_id: str, name: str) -> None:
    """Fills and saves the form that connects a sheet; the new sheet becomes the one in use."""
    open_form(app)
    fill_form(app, link(sheet_id), name)
    app.click('settings.connect_save')
    wait_row(app, name)
    if not app.until(lambda: 'settings.connect_form' not in app.ids(), 15):
        raise RuntimeError('the connect form stayed open')


def open_form(app) -> None:
    app.click('settings.connect')
    if not app.until(lambda: 'settings.link.field' in app.ids(), 10):
        raise RuntimeError('the connect form did not open')


def fill_form(app, link_text: str, name: str) -> None:
    paste_into(app, 'settings.link.field', link_text)
    if name:
        paste_into(app, 'settings.name.field', name)
    else:
        app.click('settings.name.field')
        keyboard.send_keys('^a{BACKSPACE}')


def use(app, name: str) -> None:
    row_button(app, name, 'use')
    app.until(lambda: next(r for r in rows(app) if r['name'] == name)['in_use'], 15)


def remove(app, name: str) -> None:
    """Presses Remover on a row and confirms the dialog."""
    row_button(app, name, 'remove')
    wait_dialog(app, 'Remover a planilha')
    press_in_dialog(app, 'Remover')
    wait_row(app, name, present=False)


def certificate_rows(app) -> list[str]:
    return reading.read_rows(app, 'settings.cert_details')


def certificate_file(name: str = 'cert.json', account: str = ACCOUNT) -> pathlib.Path:
    """A fake certificate (no key material) the file dialog can pick."""
    FILES.mkdir(parents=True, exist_ok=True)
    path = FILES / name
    path.write_text(json.dumps({'type': 'service_account', 'project_id': 'example-project', 'client_email': account,
                                'private_key': 'fake-test-certificate-no-key-material'}), encoding='utf-8')
    return path


def not_a_certificate(name: str = 'invalid.json') -> pathlib.Path:
    FILES.mkdir(parents=True, exist_ok=True)
    path = FILES / name
    path.write_text('this file is not a certificate', encoding='utf-8')
    return path


def pick_certificate_file(app, path: pathlib.Path) -> None:
    """Presses the certificate button (Selecionar, or the one of the empty state) and answers the file dialog."""
    app.click('settings.cert_select' if 'settings.cert_select' in app.ids() else 'settings.cert_pick')
    choose_file(app, path)


def select_certificate(app, path: pathlib.Path) -> None:
    pick_certificate_file(app, path)
    if not app.until(lambda: 'settings.cert_card' in app.ids(), 20):
        raise RuntimeError('the certificate card did not show after selecting the file')


def clear_certificate(app) -> None:
    app.click('settings.cert_clear')
    wait_dialog(app, 'Limpar certificado')
    press_in_dialog(app, 'Limpar')


def account_file(name: str) -> pathlib.Path:
    """The service account the simulation knows, as a file the file dialog can pick (the app loads it, and Google, simulated, signs for it)."""
    FILES.mkdir(parents=True, exist_ok=True)
    path = FILES / name
    path.write_text(SIMULATION.account, encoding='utf-8')
    return path


def close_the_window(app) -> None:
    """Closes the window the way a person does and waits for the app's process to end."""
    pid = app.pid
    app.window.close()
    if not app.until(lambda: not psutil.pid_exists(pid), 20):
        raise RuntimeError('closing the window did not end the app')


def settings_state(app) -> dict:
    """What Configurações shows about the setup: the certificate card, the saved sheets and the status bar."""
    open_settings(app)
    return {'certificate': ' '.join(certificate_rows(app)), 'sheets': sheet_summary(app), 'status': status(app)}
