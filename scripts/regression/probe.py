"""Throwaway discovery 2: ways to set a date, the footer row of the table, the calendar popup."""
import json
import pathlib
import subprocess
import sys
import time

from pywinauto import keyboard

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
F = 'products.date_start.field'


def field():
    return a.find(F).wrapper_object()


def click():
    a.find(F).click_input()
    time.sleep(0.3)


def strat_down():
    click(); keyboard.send_keys('{DOWN}'); time.sleep(0.4); return a.read_date(F)


def strat_typekeys():
    click(); field().type_keys('^a07122026', set_foreground=False); time.sleep(0.4); return a.read_date(F)


def strat_slashes():
    click(); keyboard.send_keys('^a07/12/2026'); time.sleep(0.4); return a.read_date(F)


def strat_setvalue():
    field().iface_value.SetValue('08/12/2026'); time.sleep(0.4); return a.read_date(F)


def strat_legacy():
    field().iface_legacy_iaccessible.SetValue('09/12/2026'); time.sleep(0.4); return a.read_date(F)


def strat_paste():
    subprocess.run(['powershell', '-NoProfile', '-Command', "Set-Clipboard -Value '10/12/2026'"], check=True)
    click(); keyboard.send_keys('^a^v'); time.sleep(0.4); return a.read_date(F)


def strat_right():
    click(); keyboard.send_keys('{HOME}11{RIGHT}12{RIGHT}2026'); time.sleep(0.4); return a.read_date(F)


def strat_digits_slow():
    click(); keyboard.send_keys('{HOME}'); 
    for ch in '05122026':
        keyboard.send_keys(ch); time.sleep(0.25)
    return a.read_date(F)


def strat_up_many():
    click(); keyboard.send_keys('{HOME}'); keyboard.send_keys('{UP 5}'); time.sleep(0.4); return a.read_date(F)


def strat_wheel():
    from pywinauto import mouse
    r = field().rectangle(); mouse.scroll(coords=(r.left + 15, (r.top + r.bottom) // 2), wheel_dist=3); time.sleep(0.4); return a.read_date(F)


for name, fn in (('down', strat_down), ('typekeys', strat_typekeys), ('slashes', strat_slashes), ('setvalue', strat_setvalue),
                 ('legacy', strat_legacy), ('paste', strat_paste), ('right', strat_right), ('digits_slow', strat_digits_slow),
                 ('up_many', strat_up_many), ('wheel', strat_wheel)):
    section('strategy_' + name, fn)
    section('shot_' + name, lambda n=name: a.shot(OUT / f'shot_{n}.png'))


def calendar():
    r = field().rectangle()
    from pywinauto import mouse
    mouse.click(coords=(r.right - 10, (r.top + r.bottom) // 2))
    time.sleep(1.5)
    import ctypes
    from PIL import ImageGrab
    ImageGrab.grab().save(OUT / 'calendar_full.png')
    wins = a.dialogs()
    desktop_tops = [(w.element_info.class_name, w.window_text(), w.element_info.process_id) for w in driver.Desktop(backend='uia').windows()]
    return {'dialogs': wins, 'tops': desktop_tops}


section('calendar', calendar)
keyboard.send_keys('{ESC}')
a.find('products.query').click_input()
time.sleep(5)


def footer():
    el = a.find('products.table.footer_row').wrapper_object()
    from pywinauto.uia_defines import IUIA
    walker = IUIA().raw_view_walker
    out = []

    def walk(e, depth):
        child = walker.GetFirstChildElement(e)
        while child:
            out.append((depth, child.CurrentControlType, child.CurrentName, child.CurrentAutomationId, child.CurrentClassName))
            walk(child, depth + 1)
            child = walker.GetNextSiblingElement(child)

    walk(el.element_info.element, 0)
    leg = {}
    try:
        leg = el.legacy_properties()
    except Exception as error:
        leg = repr(error)
    return {'raw': out, 'legacy': leg, 'texts': el.texts(), 'window_text': el.window_text()}


section('footer', footer)
section('shot_query', lambda: a.shot(OUT / 'shot_query.png'))
(OUT / 'probe.json').write_text(json.dumps(log, ensure_ascii=False, indent=1, default=str), encoding='utf-8')
a.kill()
