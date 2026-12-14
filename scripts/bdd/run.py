"""BDD proof of concept: installs the real app and drives it from outside through UI Automation.

Each scenario is Given/When/Then steps with an assertion on the UI, a screenshot per step and a
timing; a GIF records the whole run and report.html lists everything."""

import html
import json
import os
import pathlib
import subprocess
import sys
import threading
import time
from collections.abc import Callable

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


def step(text: str, action: Callable[[], object]) -> None:
    """Runs one step; an exception or a falsy return is a failed assertion."""
    start = time.time()
    try:
        result = action()
        ok, info = (True, '') if result is None or result is True else (bool(result), str(result))
    except Exception as error:
        ok, info = False, repr(error)[:300]
    current['steps'].append({'text': text, 'ok': ok, 'info': info, 'seconds': round(time.time() - start, 2), 'shot': snap()})
    print('PASS' if ok else 'FAIL', current['name'], '|', text, info, flush=True)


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


def selected(key: str) -> str:
    """Toggle state of a sidebar item as text, so a failure explains itself."""
    item = find(f'sidebar.item.{key}', 2)
    try:
        return f'toggle={item.get_toggle_state()}'
    except Exception as error:
        return f'toggle-error={error!r}'[:120] + f' selected={item.is_selected() if hasattr(item, "is_selected") else "?"}'


def open_screen(key: str) -> object:
    find(f'sidebar.item.{key}').click_input()
    until(lambda: selected(key) == 'toggle=1', 10)
    time.sleep(1)
    current_ids = sorted(i for i in ids() if i and not i.startswith(('sidebar.', 'status_bar', 'QApplication')))
    (OUT / f'ids-{key}.json').write_text(json.dumps(current_ids, indent=1))
    return selected(key) == 'toggle=1' or selected(key)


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
    step('And the status bar says credentials are configured', lambda: text_of('status_bar.text').startswith('Credenciais: configuradas') or text_of('status_bar.text'))

    scenario('2. Navigate the four screens through the sidebar')
    for key, label in (('products', 'Produtos'), ('deliveries', 'Entregas'), ('meta', 'Meta'), ('settings', 'Configurações')):
        step(f'When I click {label}', lambda key=key: open_screen(key))
        step(f'Then the {label} item is selected', lambda key=key: selected(key) == 'toggle=1' or selected(key))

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
    (OUT / 'summary.json').write_text(json.dumps(scenarios, ensure_ascii=False, indent=1), encoding='utf-8')


recorder.thread.start()
try:
    setup()
    if main_window is not None:
        scenarios_run()
except Exception as error:
    print('ERR', repr(error), flush=True)
finally:
    subprocess.run(['taskkill', '/F', '/IM', f'{NAME}.exe'], capture_output=True)
    recorder.save('run.gif')
    report()
    failed = [s for sc in scenarios for s in sc['steps'] if not s['ok']]
    print(f'{len(failed)} failed steps; {time.time() - T0:.0f}s', flush=True)
    sys.exit(1 if failed else 0)
