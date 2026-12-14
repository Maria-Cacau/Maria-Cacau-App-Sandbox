"""BDD proof of concept: installs the real app and drives it from outside through UI Automation.

Each scenario is Given/When/Then steps with an assertion on the UI, a screenshot per step and a
timing; a GIF records the whole run and report.html lists everything."""

import ctypes
import html
import json
import os
import pathlib
import subprocess
import sys
import threading
from ctypes import wintypes
import time
from collections.abc import Callable

import psutil
from PIL import Image, ImageGrab
from pywinauto import Desktop

INSTALLER, OUT = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
NAME = 'MC Consultas'
EXE = pathlib.Path(os.environ['LOCALAPPDATA']) / 'Programs' / NAME / f'{NAME}.exe'
T0 = time.time()


class Recorder:
    """Records the screen into a GIF; equal frames collapse into one with the summed duration."""

    def __init__(self) -> None:
        self.frames: list = []
        self.times: list[float] = []
        self.stop_flag = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        last = b''
        while not self.stop_flag.is_set():
            image = ImageGrab.grab()
            image = image.resize((960, image.height * 960 // image.width), Image.LANCZOS)
            data = image.tobytes()
            if data != last:
                self.frames.append(image.quantize(colors=128, dither=Image.Dither.NONE))
                self.times.append(time.time())
                last = data
            time.sleep(0.15)

    def save(self, name: str) -> None:
        self.stop_flag.set()
        self.thread.join(10)
        if not self.frames:
            return
        ends = self.times[1:] + [time.time()]
        durations = [int(min(end - start, 2.0) * 1000) for start, end in zip(self.times, ends)]
        self.frames[0].save(OUT / name, save_all=True, append_images=self.frames[1:], duration=durations, loop=0)


recorder = Recorder()
scenarios: list[dict] = []
diag: list = []
current: dict = {}
main_window = None
PID = 0
shots = 0


def snap() -> str:
    global shots
    shots += 1
    name = f'{shots:02d}.png'
    ImageGrab.grab().save(OUT / name)
    return name


def probe() -> str:
    """What the UIA side currently reads from the status bar, with the window it reads from."""
    try:
        fresh = Desktop(backend='uia').window(handle=main_window.handle).child_window(auto_id='status_bar.text')
        return f'pid={PID} hwnd={main_window.handle} status="{fresh.window_text()}"'
    except Exception as error:
        return f'probe-error={error!r}'[:150]


def step(text: str, action: Callable[[], object], expect_fail: bool = False) -> None:
    """Runs one step. Only exactly True (or None) passes; an exception or anything else is a failed
    assertion. With expect_fail the step is a negative control: it passes only when the assertion fails."""
    start = time.time()
    try:
        result = action()
        asserted = result is None or result is True
        info = '' if asserted else repr(result)
    except Exception as error:
        asserted, info = False, repr(error)[:300]
    ok = (not asserted) if expect_fail else asserted
    if expect_fail:
        info = f'expected failure, assertion {"held (BAD)" if asserted else "failed as intended"}: {info}'
    seen = probe() if main_window is not None else ''
    current['steps'].append({'text': text, 'ok': ok, 'info': info, 'seconds': round(time.time() - start, 2),
                             'shot': snap(), 'uia': seen})
    print('PASS' if ok else 'FAIL', current['name'], '|', text, info, '|', seen, flush=True)


def scenario(name: str) -> None:
    global current
    current = {'name': name, 'steps': [], 'started': time.time()}
    scenarios.append(current)


def find(auto_id: str, timeout: float = 15):
    element = main_window.child_window(auto_id=auto_id)
    element.wait('exists', timeout=timeout)
    return element


def text_of(auto_id: str) -> str:
    return find(auto_id).window_text()


def until(condition: Callable[[], object], seconds: float = 20) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        try:
            if condition():
                return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def ids() -> set[str]:
    return {e.element_info.automation_id for e in main_window.descendants()}


def screen_ids(key: str) -> set[str]:
    return {i for i in ids() if i.startswith(f'{key}.') and not i.startswith('sidebar.')}


def only_screen(key: str) -> object:
    others = {k for k in ('products', 'deliveries', 'meta', 'settings') if k != key and screen_ids(k)}
    return not others or sorted(others)


def open_screen(key: str) -> bool:
    """Clicks the sidebar item; true only when that screen's own identifiers are in a freshly read tree."""
    find(f'sidebar.item.{key}').click_input()
    reached = until(lambda: bool(screen_ids(key)), 10)
    current_ids = sorted(i for i in ids() if i and not i.startswith(('sidebar.', 'status_bar', 'QApplication')))
    (OUT / f'ids-{key}.json').write_text(json.dumps(current_ids, indent=1))
    return reached


def dialog_texts() -> list[str]:
    """Texts of every top-level window of the app (modal dialogs are separate windows)."""
    texts = []
    for w in Desktop(backend='uia').windows():
        if w.element_info.process_id == PID:
            texts += [e.window_text() for e in w.descendants()]
    return texts


def setup() -> None:
    global main_window
    scenario('Setup')
    code = [0]
    step('Given the installer runs silently', lambda: subprocess.run(
        [str(INSTALLER), '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'], timeout=300).returncode == 0)
    step('Then the app exe is installed per user', EXE.is_file)
    def instances(label: str) -> list:
        rows = []
        for p in psutil.process_iter(['pid', 'ppid', 'name', 'create_time']):
            if p.info['name'] == f'{NAME}.exe':
                try:
                    flag = p.environ().get('MC_ENVIRONMENT')
                except Exception as error:
                    flag = repr(error)[:40]
                rows.append({'pid': p.info['pid'], 'ppid': p.info['ppid'], 'MC_ENVIRONMENT': flag})
        diag.append({label: rows})
        print(label, rows, flush=True)
        return rows

    time.sleep(5)
    instances('after-install')
    subprocess.run(['taskkill', '/F', '/IM', f'{NAME}.exe'], capture_output=True)
    until(lambda: not instances('wait-gone'), 15)
    global PID
    proc = subprocess.Popen([str(EXE)], env=dict(os.environ, MC_ENVIRONMENT='test'))

    PID = proc.pid

    def attach() -> bool:
        global main_window
        for w in Desktop(backend='uia').windows():
            if w.element_info.process_id == proc.pid and w.window_text():
                main_window = Desktop(backend='uia').window(handle=w.handle)
                return True
        return False

    step('When the app is launched with fake data (MC_ENVIRONMENT=test)', lambda: until(attach, 60))
    time.sleep(3)
    instances('after-launch')
    diag.append({'windows': [(w.element_info.process_id, w.handle, w.window_text()) for w in Desktop(backend='uia').windows()]})
    if main_window is not None:
        user32 = ctypes.windll.user32
        user32.SetProcessDPIAware()
        user32.ShowWindow(main_window.handle, 3)  # SW_MAXIMIZE
        time.sleep(3)
        rect = wintypes.RECT()
        user32.GetWindowRect(main_window.handle, ctypes.byref(rect))
        dpi = ctypes.windll.shcore.GetScaleFactorForDevice(0)
        diag.append({'screen': [user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)],
                     'window': [rect.right - rect.left, rect.bottom - rect.top], 'dpi_scale_percent': dpi})
        step('Then the screen is 1920 wide and the window is maximized', lambda: (
            user32.GetSystemMetrics(0) == 1920 and rect.right - rect.left >= 1900) or repr(diag[-1]))
    step('Then the UIA tree is readable', lambda: main_window is not None and until(lambda: 'status_bar.trailing' in ids(), 30))
    if main_window is not None:
        rows = [{'type': e.element_info.control_type, 'name': e.element_info.name, 'id': e.element_info.automation_id,
                 'class': e.element_info.class_name} for e in main_window.descendants()]
        (OUT / 'uia-tree.json').write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding='utf-8')


def scenarios_run() -> None:
    scenario('1. Open the app and see the version in the footer')
    step('Given the app is open', lambda: main_window.exists())
    step('And the fake sheet finishes loading (up to 60s)', lambda: until(lambda: 'Planilha selecionada' in text_of('status_bar.text'), 60) or text_of('status_bar.text'))
    step('Then the footer shows v6.0.0', lambda: text_of('status_bar.trailing') == 'v6.0.0' or text_of('status_bar.trailing'))
    step('Negative control: the footer shows v9.9.9', lambda: text_of('status_bar.trailing') == 'v9.9.9', expect_fail=True)
    step('And the status bar says credentials are configured', lambda: text_of('status_bar.text').startswith('Credenciais: configuradas') or text_of('status_bar.text'))

    scenario('2. Navigate the four screens through the sidebar')
    for key, label in (('products', 'Produtos'), ('deliveries', 'Entregas'), ('meta', 'Meta'), ('settings', 'Configurações')):
        step(f'When I click {label}', lambda key=key: open_screen(key))
        step(f'Then only {label} identifiers are in the tree (no other screen)', lambda key=key: only_screen(key))

    scenario('3. Query Produtos with fake data')
    step('Given I am on Produtos', lambda: open_screen('products'))
    step('And no result is shown yet', lambda: 'products.empty_state' in ids())
    step('When I click Consultar', lambda: find('products.query').click_input())
    ready = 'Planilha selecionada' in text_of('status_bar.text')
    if ready:
        step('Then the empty state disappears', lambda: until(lambda: 'products.empty_state' not in ids(), 30))
        step('And the orders stat is above zero', lambda: until(lambda: any(c.isdigit() and c != '0' for c in
             ' '.join(e.window_text() for e in main_window.descendants()
                      if e.element_info.automation_id.startswith('products.stat_orders')))))
    else:
        step('Then the app explains the data source is not ready (no sheet in this run)',
             lambda: until(lambda: any('não configurados' in t for t in dialog_texts()), 20))


def widths() -> None:
    scenario('4. Configurações buttons across window widths')
    user32 = ctypes.windll.user32
    handle = main_window.handle
    step('Given I am on Configurações', lambda: open_screen('settings'))
    for width in (1024, 1280, 1366, 1440, 1920):
        def resize(width: int = width) -> object:
            user32.ShowWindow(handle, 9)  # SW_RESTORE
            time.sleep(2)
            for _ in range(3):
                user32.SetWindowPos(handle, 0, 0, 0, width, 1000, 0x0004)  # SWP_NOZORDER
                time.sleep(1.5)
            rect = wintypes.RECT()
            user32.GetWindowRect(handle, ctypes.byref(rect))
            buttons = {e.window_text(): e.rectangle().width() for e in main_window.descendants()
                       if e.element_info.control_type == 'Button' and e.window_text().startswith(('Renom', 'Remov'))}
            diag.append({'width': width, 'window': [rect.right - rect.left, rect.bottom - rect.top], 'buttons': buttons})
            return rect.right - rect.left == width or repr(diag[-1])
        step(f'When the window is {width} px wide', resize)
    diag.append('buttons-note: UIA name is the full text even when painted cut; judge by screenshots')


def report() -> None:
    rows = []
    for sc in scenarios:
        ok = all(s['ok'] for s in sc['steps'])
        rows.append(f'<h2>{"PASS" if ok else "FAIL"} - {html.escape(sc["name"])} ({sum(s["seconds"] for s in sc["steps"]):.1f}s)</h2><table>')
        for s in sc['steps']:
            rows.append(f'<tr><td>{"PASS" if s["ok"] else "FAIL"}</td><td>{html.escape(s["text"])}<br><small>{html.escape(s["info"])}</small></td>'
                        f'<td>{s["seconds"]}s</td><td><a href="{s["shot"]}"><img src="{s["shot"]}" width="320"></a></td></tr>')
        rows.append('</table>')
    body = ''.join(rows)
    (OUT / 'report.html').write_text(
        '<meta charset="utf-8"><style>body{font-family:sans-serif}td{border:1px solid #ccc;padding:4px;vertical-align:top}</style>'
        f'<h1>BDD on the installed app</h1><p>Total {time.time() - T0:.0f}s</p><img src="run.gif" width="640">{body}', encoding='utf-8')
    (OUT / 'diag.json').write_text(json.dumps(diag, ensure_ascii=False, indent=1, default=str))
    (OUT / 'summary.json').write_text(json.dumps(scenarios, ensure_ascii=False, indent=1), encoding='utf-8')


recorder.thread.start()
try:
    setup()
    if main_window is not None:
        scenarios_run()
        widths()
except Exception as error:
    print('ERR', repr(error), flush=True)
finally:
    subprocess.run(['taskkill', '/F', '/IM', f'{NAME}.exe'], capture_output=True)
    recorder.save('run.gif')
    report()
    failed = [s for sc in scenarios for s in sc['steps'] if not s['ok']]
    print(f'{len(failed)} failed steps; {time.time() - T0:.0f}s', flush=True)
    sys.exit(1 if failed else 0)
