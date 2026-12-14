"""Throwaway discovery 3: date paste through the real driver, table footer, cell reading."""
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
        log[name] = f'ERROR {error!r}'[:800]
    print(name, '->', str(log[name])[:400], flush=True)


driver.install(pathlib.Path(sys.argv[1]))
a = driver.App()
section('launch', lambda: a.launch())
section('set_start', lambda: a.set_date('products.date_start.field', '07/12/2026'))
section('set_end', lambda: a.set_date('products.date_end.field', '13/12/2026'))
section('read', lambda: (a.read_date('products.date_start.field'), a.read_date('products.date_end.field')))
section('shot_dates', lambda: a.shot(OUT / 'shot_dates.png'))
a.find('products.query').click_input()
section('wait_result', lambda: driver.until(lambda: 'products.empty_state' not in a.ids(), 30))
time.sleep(2)
section('cards', lambda: {k: a.text_of(f'products.{k}.value') for k in ('stat_orders', 'stat_items', 'stat_unique')})
section('shot_query', lambda: a.shot(OUT / 'shot_query.png'))
section('cells', lambda: [e.window_text() for e in a.elements('') if e.element_info.control_type == 'DataItem'])
section('dialogs', a.dialogs)


def walk_raw(auto_id, max_depth=6):
    from pywinauto.uia_defines import IUIA
    walker = IUIA().raw_tree_walker
    start = a.find(auto_id).wrapper_object().element_info.element
    out = []

    def walk(e, depth):
        if depth > max_depth:
            return
        child = walker.GetFirstChildElement(e)
        while child:
            out.append((depth, child.CurrentControlType, child.CurrentName, child.CurrentAutomationId[-40:], child.CurrentClassName))
            walk(child, depth + 1)
            child = walker.GetNextSiblingElement(child)

    walk(start, 0)
    return out


section('raw_footer', lambda: walk_raw('products.table.footer_row'))
section('raw_table', lambda: walk_raw('products.table', 3))
section('legacy_footer', lambda: a.find('products.table.footer_row').wrapper_object().legacy_properties())
section('footer_texts', lambda: a.find('products.table.footer_row').wrapper_object().texts())
section('footer_parent_children', lambda: [(c.friendly_class_name(), c.window_text(), c.element_info.automation_id[-30:]) for c in a.find('products.table').wrapper_object().children()])
(OUT / 'probe.json').write_text(json.dumps(log, ensure_ascii=False, indent=1, default=str), encoding='utf-8')
a.kill()
