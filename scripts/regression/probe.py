"""Throwaway discovery on the installed app: window capture, date fields, tree after a query."""
import json
import pathlib
import sys
import time

import app as driver

OUT = pathlib.Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
log = {}


def section(name, fn):
    try:
        log[name] = fn()
    except Exception as error:
        log[name] = f'ERROR {error!r}'[:600]
    print(name, '->', str(log[name])[:300], flush=True)


driver.install(pathlib.Path(sys.argv[1]))
a = driver.App()
section('launch', lambda: a.launch())
section('screen', lambda: [driver.user32.GetSystemMetrics(0), driver.user32.GetSystemMetrics(1)])
section('bounds', lambda: a.bounds())
section('shot0', lambda: a.shot(OUT / 'shot0.png'))


def field_props():
    f = a.find('products.date_start.field')
    w = f.wrapper_object()
    out = {'text': w.window_text(), 'class': w.friendly_class_name(), 'rect': str(w.rectangle())}
    for name, fn in (('get_value', lambda: w.get_value()), ('iface_value', lambda: w.iface_value.CurrentValue),
                     ('legacy', lambda: w.legacy_properties()), ('iface_range', lambda: w.iface_range_value.CurrentValue),
                     ('children', lambda: [(c.friendly_class_name(), c.window_text(), c.element_info.automation_id) for c in w.children()]),
                     ('text_prop', lambda: w.element_info.rich_text), ('name', lambda: w.element_info.name)):
        try:
            out[name] = fn()
        except Exception as error:
            out[name] = f'ERR {error!r}'[:150]
    return out


section('field_props', field_props)
section('read_start', lambda: a.read_date('products.date_start.field'))
for strategy in ('select-all', 'home'):
    def attempt(strategy=strategy):
        from pywinauto import keyboard
        a.find('products.date_start.field').click_input()
        keyboard.send_keys('^a' if strategy == 'select-all' else '{HOME}')
        keyboard.send_keys('07122026')
        time.sleep(0.5)
        return a.read_date('products.date_start.field')
    section(f'type_{strategy}', attempt)
section('set_dates', lambda: (a.set_date('products.date_start.field', '07/12/2026'), a.set_date('products.date_end.field', '13/12/2026'), a.read_date('products.date_start.field'), a.read_date('products.date_end.field')))
section('shot_dates', lambda: a.shot(OUT / 'shot_dates.png'))
section('click_query', lambda: a.find('products.query').click_input())
time.sleep(6)
section('shot_query', lambda: a.shot(OUT / 'shot_query.png'))


def tree():
    rows = []
    for e in a.window.descendants():
        i = e.element_info
        r = e.rectangle()
        rows.append({'type': i.control_type, 'name': i.name, 'id': i.automation_id, 'class': i.class_name, 'rect': [r.left, r.top, r.right, r.bottom]})
    return rows


section('tree', tree)
section('dialogs', a.dialogs)
(OUT / 'probe.json').write_text(json.dumps(log, ensure_ascii=False, indent=1, default=str), encoding='utf-8')
a.kill()
