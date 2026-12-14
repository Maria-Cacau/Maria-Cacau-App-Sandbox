"""TEMPORARY probe of the installed app's UI Automation tree."""

import subprocess
import time

from pywinauto import Desktop, clipboard, keyboard

from regression_api import scenario


def dump(app, label):
    rows = []
    for e in app.window.descendants():
        info = e.element_info
        try:
            r = info.rectangle
            rows.append([info.automation_id, str(info.control_type), info.name[:80], info.class_name, [r.left, r.top, r.right, r.bottom], bool(info.enabled)])
        except Exception as exc:
            rows.append(['ERR', repr(exc)[:60]])
    return {f'probe:{label}': rows}


def tops(app):
    out = []
    for w in Desktop(backend='uia').windows():
        try:
            out.append([w.element_info.process_id, w.window_text(), w.element_info.class_name, [[e.element_info.automation_id, str(e.element_info.control_type), e.window_text()[:80]] for e in w.descendants()][:80]])
        except Exception as exc:
            out.append(['ERR', repr(exc)[:60]])
    return {'probe:tops': out}


def safe(function, *args):
    try:
        return function(*args)
    except Exception as exc:
        return {'probe:error': repr(exc)[:300]}


def click_set(app, auto_ids):
    for i in auto_ids:
        try:
            app.click(i)
            time.sleep(1.5)
        except Exception as exc:
            return {'probe:click-error': f'{i}: {exc!r}'[:200]}
    return {}


def set_query(app, start, end):
    app.click('sidebar.item.products')
    app.set_date('products.date_start.field', start)
    app.set_date('products.date_end.field', end)
    app.click('products.query')
    time.sleep(3)


def clip():
    try:
        return {'probe:clip': clipboard.GetData()}
    except Exception as exc:
        return {'probe:clip-error': repr(exc)[:200]}


@scenario(start='launch')
def test_probe_a(ctx):
    ctx.step(lambda a: safe(dump, a, 'launch'))
    ctx.step(lambda a: (set_query(a, '07/12/2026', '13/12/2026'), safe(dump, a, 'products-queried'))[1])
    def tabs(a):
        out = {}
        ids = sorted(i for i in a.ids() if i.startswith('products.tabs'))
        out['probe:tab-ids'] = ids
        for i in ids:
            try:
                a.click(i)
                time.sleep(1.5)
                out.update(dump(a, f'tab-{i}'))
            except Exception as exc:
                out[f'probe:tab-error-{i}'] = repr(exc)[:200]
        return out
    ctx.step(tabs)
    def copy_save(a):
        out = {}
        a.click('products.copy'); time.sleep(1); out.update(clip())
        a.click('products.save'); time.sleep(3); out.update(tops(a))
        keyboard.send_keys('{ESC}'); time.sleep(1)
        return out
    ctx.step(copy_save)


@scenario(start='launch')
def test_probe_b(ctx):
    def deliveries(a):
        a.click('sidebar.item.deliveries'); time.sleep(2)
        out = dump(a, 'deliveries-empty')
        a.set_date('deliveries.date.field', '08/12/2026')
        a.click('deliveries.query'); time.sleep(3)
        out.update(dump(a, 'deliveries-0812'))
        a.click('deliveries.copy'); time.sleep(1); out.update(clip())
        a.set_date('deliveries.date.field', '11/01/2027')
        a.click('deliveries.query'); time.sleep(3)
        out.update(dump(a, 'deliveries-1101'))
        return out
    ctx.step(lambda a: safe(deliveries, a))
    def deliveries_save(a):
        a.click('deliveries.save'); time.sleep(3)
        out = tops(a); keyboard.send_keys('{ESC}'); time.sleep(1)
        return out
    ctx.step(lambda a: safe(deliveries_save, a))
    def meta(a):
        a.click('sidebar.item.meta'); time.sleep(2)
        out = dump(a, 'meta-empty')
        a.click('meta.number'); keyboard.send_keys('^a{BACKSPACE}'); keyboard.send_keys('91001,0')
        a.click('meta.search'); time.sleep(3)
        out.update(dump(a, 'meta-found'))
        return out
    ctx.step(lambda a: safe(meta, a))


@scenario(start='launch')
def test_probe_c(ctx):
    def settings(a):
        a.click('sidebar.item.settings'); time.sleep(3)
        out = dump(a, 'settings')
        a.click('settings.connect'); time.sleep(1.5)
        out.update(dump(a, 'settings-connect-form'))
        return out
    ctx.step(lambda a: safe(settings, a))
    def cert(a):
        out = {}
        a.click('settings.connect_cancel'); time.sleep(1)
        a.click('settings.cert_select'); time.sleep(3)
        out.update(tops(a)); keyboard.send_keys('{ESC}'); time.sleep(1)
        return out
    ctx.step(lambda a: safe(cert, a))
    def remove(a):
        out = {}
        ids = sorted(i for i in a.ids() if i.startswith('settings.sheet_remove'))
        out['probe:remove-ids'] = ids
        if ids:
            a.click(ids[0]); time.sleep(2)
            out.update(tops(a)); keyboard.send_keys('{ESC}'); time.sleep(1)
        return out
    ctx.step(lambda a: safe(remove, a))


@scenario(start='launch')
def test_probe_d(ctx):
    def updates(a):
        a.click('sidebar.item.settings'); time.sleep(2)
        out = {'probe:updates-ids': sorted(i for i in a.ids() if i.startswith('updates'))}
        return out
    ctx.step(lambda a: safe(updates, a))
    def check(a):
        a.click('updates.check'); time.sleep(6)
        return dump(a, 'after-check')
    ctx.step(lambda a: safe(check, a))
    def env(a):
        import os
        return {'probe:env': {k: os.environ.get(k, '') for k in ('USERPROFILE', 'LOCALAPPDATA', 'RUNNER_TEMP', 'CI')},
                'probe:version': subprocess.run(['powershell', '-c', '(Get-Item "$env:LOCALAPPDATA\\Programs\\MC Consultas\\MC Consultas.exe").VersionInfo.FileVersion'], capture_output=True, text=True).stdout}
    ctx.step(lambda a: safe(env, a))
    ctx.step(lambda a: safe(dump, a, 'final'))
