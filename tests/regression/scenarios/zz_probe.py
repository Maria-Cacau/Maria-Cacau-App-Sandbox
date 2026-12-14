"""TEMPORARY probe 2 of the installed app's UI Automation tree."""

import subprocess
import time

from pywinauto import Desktop, clipboard, keyboard, mouse
from pywinauto.uia_defines import IUIA

from regression_api import scenario


def dump(app, label, root=None, limit=400):
    rows = []
    for e in (root or app.window).descendants()[:limit]:
        info = e.element_info
        try:
            r = info.rectangle
            rows.append([info.automation_id, str(info.control_type), info.name[:80], info.class_name, [r.left, r.top, r.right, r.bottom], bool(info.enabled)])
        except Exception as exc:
            rows.append(['ERR', repr(exc)[:60]])
    return {f'probe:{label}': rows}


def props(app, auto_id):
    out = {}
    try:
        e = app.find(auto_id, 3)
    except Exception as exc:
        return {'missing': repr(exc)[:80]}
    for name, getter in (('text', lambda: e.window_text()), ('legacy', lambda: e.legacy_properties()), ('children', lambda: [[c.element_info.automation_id, c.window_text()] for c in e.children()]),
                         ('value', lambda: e.iface_value.CurrentValue), ('help', lambda: e.element_info.element.CurrentHelpText),
                         ('name', lambda: e.element_info.element.CurrentName), ('full', lambda: e.element_info.element.CurrentItemStatus),
                         ('aria', lambda: e.element_info.element.CurrentAriaProperties), ('localized', lambda: e.element_info.element.CurrentLocalizedControlType)):
        try:
            out[name] = getter()
        except Exception as exc:
            out[name] = f'ERR {exc!r}'[:100]
    return out


def at_point(x, y):
    try:
        from comtypes import POINT
        element = IUIA().iuia.ElementFromPoint(POINT(x, y))
        return [element.CurrentAutomationId, element.CurrentName, element.CurrentClassName, str(element.CurrentControlType)]
    except Exception as exc:
        return f'ERR {exc!r}'[:150]


def safe(function, *args):
    try:
        return function(*args)
    except Exception as exc:
        return {'probe:error': repr(exc)[:300]}


def clip():
    try:
        return {'probe:clip': clipboard.GetData()}
    except Exception as exc:
        return {'probe:clip-error': repr(exc)[:200]}


def dialog_dump(app, title):
    out = {}
    try:
        dialog = app.window.child_window(title=title, control_type='Window')
        dialog.wait('exists', timeout=10)
        out.update(dump(app, f'dialog-{title}', dialog, 300))
        out['probe:dialog-handle'] = dialog.handle
    except Exception as exc:
        out['probe:dialog-error'] = repr(exc)[:200]
    return out


def apps_top(app):
    out = []
    for w in Desktop(backend='uia').windows():
        if w.element_info.process_id == app.pid:
            out.append([w.window_text(), w.element_info.class_name, w.handle == app.window.handle])
    return {'probe:app-tops': out}


@scenario(start='launch')
def test_probe_a(ctx):
    def painted(a):
        out = {}
        a.click('sidebar.item.settings'); time.sleep(2)
        for i in ('settings.cert_details', 'updates.details', 'settings.about_details', 'settings.table.table'):
            out[f'probe:props-{i}'] = props(a, i)
        r = a.rect_of('settings.table.table')
        left, top, _, _ = a.bounds()
        out['probe:table-rect'] = r
        # cell widgets: look under the points where the badge and buttons are drawn
        y = top + r[1] + 55
        out['probe:at-points'] = {str(x): at_point(left + x, y) for x in (1450, 1480, 1500, 1615, 1700, 1800)}
        out['probe:table-children'] = [[c.element_info.control_type.__str__(), c.window_text(), [d.window_text() for d in c.children()]] for c in a.find('settings.table.table').children()][:12]
        return out
    ctx.step(lambda a: safe(painted, a))
    def clip_ocr(a):
        ps = ('Add-Type -AssemblyName System.Runtime.WindowsRuntime; '
              '[void][Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]; '
              '$e=[Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages(); if($e){"OCR ok: "+$e.RecognizerLanguage.LanguageTag}else{"OCR none"}')
        r = subprocess.run(['powershell', '-NoProfile', '-c', ps], capture_output=True, text=True, timeout=60)
        return {'probe:ocr': (r.stdout + r.stderr)[:400]}
    ctx.step(lambda a: safe(clip_ocr, a))
    def meta(a):
        out = {}
        a.click('sidebar.item.meta'); time.sleep(1.5)
        a.click('meta.number'); keyboard.send_keys('^a{BACKSPACE}'); keyboard.send_keys('91001,0')
        a.click('meta.search'); time.sleep(3)
        for i in ('meta.order', 'meta.data', 'meta.notice'):
            out[f'probe:props-{i}'] = props(a, i)
        a.click('meta.send'); time.sleep(4)
        out.update(dump(a, 'meta-after-send'))
        out.update(apps_top(a))
        return out
    ctx.step(lambda a: safe(meta, a))
    def tabs(a):
        out = {}
        a.click('sidebar.item.products'); time.sleep(1)
        a.set_date('products.date_start.field', '07/12/2026'); a.set_date('products.date_end.field', '13/12/2026')
        a.click('products.query'); time.sleep(3)
        for name in ('Por Dia', 'Por Pedido'):
            a.window.child_window(title=name, control_type='TabItem').click_input(); time.sleep(1.5)
            out.update(dump(a, f'tab-{name}'))
        return out
    ctx.step(lambda a: safe(tabs, a))


@scenario(start='launch')
def test_probe_b(ctx):
    def save_dialog(a):
        out = {}
        a.click('sidebar.item.products')
        a.set_date('products.date_start.field', '07/12/2026'); a.set_date('products.date_end.field', '13/12/2026')
        a.click('products.query'); time.sleep(3)
        a.click('products.save'); time.sleep(3)
        out.update(dialog_dump(a, 'Salvar resumo'))
        out.update(apps_top(a))
        keyboard.send_keys('{ESC}'); time.sleep(1)
        return out
    ctx.step(lambda a: safe(save_dialog, a))
    def cert_dialog(a):
        out = {}
        a.click('sidebar.item.settings'); time.sleep(2)
        a.click('settings.cert_select'); time.sleep(3)
        out.update(dialog_dump(a, 'Selecione o certificado'))
        keyboard.send_keys('{ESC}'); time.sleep(1)
        return out
    ctx.step(lambda a: safe(cert_dialog, a))
    def remove_confirm(a):
        out = {}
        left, top, _, _ = a.bounds()
        r = a.rect_of('settings.table.table')
        for x in (1815, 1700):
            mouse.click(coords=(left + x, top + r[1] + 55)); time.sleep(2)
            out[f'probe:tops-{x}'] = apps_top(a)
            out.update(dump(a, f'after-click-{x}', None, 400))
            break
        return out
    ctx.step(lambda a: safe(remove_confirm, a))


@scenario(start='launch')
def test_probe_c(ctx):
    def delivery0712(a):
        out = {}
        a.click('sidebar.item.deliveries'); time.sleep(1)
        a.set_date('deliveries.date.field', '07/12/2026')
        a.click('deliveries.query'); time.sleep(3)
        out.update(dump(a, 'deliveries-0712'))
        a.click('deliveries.copy'); time.sleep(1); out.update(clip())
        a.set_date('deliveries.date.field', '11/01/2027')
        a.click('deliveries.query'); time.sleep(3)
        out['probe:chart'] = props(a, 'deliveries.chart')
        a.click('deliveries.copy'); time.sleep(1); out.update(clip())
        return out
    ctx.step(lambda a: safe(delivery0712, a))
    ctx.step(lambda a: safe(lambda: {'probe:ids': sorted(a.ids())}, a))
    def sheet(a):
        out = {}
        a.click('sidebar.item.settings'); time.sleep(1)
        a.click('settings.connect'); time.sleep(1)
        a.click('settings.link'); keyboard.send_keys('https://example.com/spreadsheets/d/outra-planilha/edit', with_spaces=True)
        a.click('settings.name'); keyboard.send_keys('Outra planilha', with_spaces=True)
        a.click('settings.connect_save'); time.sleep(4)
        out.update(dump(a, 'after-connect'))
        return out
    ctx.step(lambda a: safe(sheet, a))
    ctx.step(lambda a: safe(dump, a, 'final'))
