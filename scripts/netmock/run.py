"""Net-mock proof: the INSTALLED app, in normal (production) mode, reaches Meta, Google OAuth and Google
Sheets through a local mitmdump configured only by environment variables (HTTPS_PROXY, REQUESTS_CA_BUNDLE,
SSL_CERT_FILE). The addon answers as the services and a scenario is switched while the app is open.
Every host the addon does not simulate is killed, and the app/proxy sockets are sampled for non-loopback peers."""

import json
import os
import pathlib
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from ctypes import windll

import psutil
from PIL import Image, ImageGrab
from pywinauto import Desktop
from pywinauto.keyboard import send_keys

INSTALLER, OUT = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
HERE = pathlib.Path(__file__).parent
OUT.mkdir(parents=True, exist_ok=True)
WORK = pathlib.Path(os.environ['RUNNER_TEMP']) / 'netmock'
WORK.mkdir(parents=True, exist_ok=True)
NAME = 'MC Consultas'
EXE = pathlib.Path(os.environ['LOCALAPPDATA']) / 'Programs' / NAME / f'{NAME}.exe'
PORT = 18081
T0 = time.time()
log: list[dict] = []
shots = 0
peers: set[str] = set()
sampling = threading.Event()


def control(**settings: object) -> None:
    (WORK / 'control.json').write_text(json.dumps(settings))


def snap(label: str) -> str:
    global shots
    shots += 1
    name = f'{shots:02d}-{label}.png'
    ImageGrab.grab().save(OUT / name)
    return name


def note(event: str, **extra: object) -> None:
    log.append({'t': round(time.time() - T0, 1), 'event': event, **extra})
    print(event, extra, flush=True)


def sample_connections(pids: Callable[[], list[int]]) -> None:
    """Remote peers of the app and the proxy that are not loopback: the proof nothing left the machine."""
    while not sampling.is_set():
        for pid in pids():
            try:
                for conn in psutil.Process(pid).net_connections(kind='inet'):
                    if conn.raddr and conn.raddr.ip not in ('127.0.0.1', '::1'):
                        peers.add(f'{pid}:{conn.raddr.ip}:{conn.raddr.port}:{conn.status}')
            except psutil.Error:
                pass
        time.sleep(0.3)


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


def start_proxy() -> subprocess.Popen:
    env = dict(os.environ, NETLAB_DIR=str(WORK))
    subprocess.run([sys.executable, str(HERE / 'make_fixtures.py'), str(WORK)], check=True)
    process = subprocess.Popen(
        ['mitmdump', '-q', '--listen-host', '127.0.0.1', '--listen-port', str(PORT), '--set', f'confdir={WORK / "confdir"}',
         '--set', 'connection_strategy=lazy', '-s', str(HERE / 'addon.py')],
        env=env, stdout=(OUT / 'mitm.log').open('w'), stderr=subprocess.STDOUT)
    until(lambda: (WORK / 'confdir' / 'mitmproxy-ca-cert.pem').exists(), 30)
    time.sleep(2)
    return process


def seed_app_data() -> None:
    """The same files a configured install holds (credentials in the folder the app falls back to)."""
    data = pathlib.Path.home() / '.mariacacau'
    data.mkdir(parents=True, exist_ok=True)
    (data / 'google-credentials.credential').write_text((WORK / 'fixtures' / 'service_account.json').read_text())
    (data / 'meta-access-token.credential').write_text('NETLAB-FAKE-META-TOKEN')
    (data / 'storage-index').write_text(json.dumps({'google-credentials': 'file', 'meta-access-token': 'file'}))
    (data / 'meta-settings.json').write_text(json.dumps({'dataset_id': '123456789012345', 'test_event_code': 'TEST12345'}))
    (data / 'sheets.json').write_text(json.dumps([{'nome': 'Planilha de teste', 'sheet_id': 'planilha-de-teste'}]))
    (data / 'active-sheet.json').write_text(json.dumps('planilha-de-teste'))


def launch() -> tuple[subprocess.Popen, object]:
    ca = str(WORK / 'confdir' / 'mitmproxy-ca-cert.pem')
    env = {k: v for k, v in os.environ.items() if k != 'MC_ENVIRONMENT'}
    env.update(HTTPS_PROXY=f'http://127.0.0.1:{PORT}', REQUESTS_CA_BUNDLE=ca, SSL_CERT_FILE=ca, NO_PROXY='127.0.0.1,localhost')
    process = subprocess.Popen([str(EXE)], env=env)
    holder: dict = {}

    def attach() -> bool:
        for w in Desktop(backend='uia').windows():
            if w.element_info.process_id == process.pid and w.window_text():
                holder['w'] = Desktop(backend='uia').window(handle=w.handle)
                return True
        return False

    note('app attached', ok=until(attach, 90))
    window = holder.get('w')
    if window is not None:
        windll.user32.ShowWindow(window.handle, 3)
        time.sleep(3)
    return process, window


def texts(window) -> list[str]:
    return [t for t in (e.window_text() for e in window.descendants()) if t]


def meta_search(window, number: str) -> None:
    box = window.child_window(auto_id='meta.number')
    box.click_input()
    send_keys('^a{BACKSPACE}')
    send_keys(number, with_spaces=True)
    window.child_window(auto_id='meta.search').click_input()


def read(window, auto_id: str) -> str:
    try:
        return window.child_window(auto_id=auto_id).window_text()
    except Exception as error:
        return f'<{error!r}>'[:80]


def send_and_show(window, number: str, mode: str, label: str) -> None:
    control(meta=mode, google='ok', sheets='ok')
    meta_search(window, number)
    until(lambda: read(window, 'meta.notice') not in ('', ), 30)
    time.sleep(1)
    before = snap(f'{label}-found')
    note(f'{label}: order found', notice=read(window, 'meta.notice'), file=before)
    previous = read(window, 'meta.notice')
    window.child_window(auto_id='meta.send').click_input()
    time.sleep(1)
    snap(f'{label}-sending')
    until(lambda: read(window, 'meta.notice') != previous, 45)
    time.sleep(1.5)
    note(f'{label}: result', mode=mode, notice=read(window, 'meta.notice'), detail=read(window, 'meta.note'), file=snap(f'{label}-result'))


def main() -> None:
    proxy = start_proxy()
    seed_app_data()
    subprocess.run([str(INSTALLER), '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'], timeout=300, check=True)
    note('installed', exe=EXE.is_file())
    subprocess.run(['taskkill', '/F', '/IM', f'{NAME}.exe'], capture_output=True)
    time.sleep(3)
    app, window = launch()
    pids = lambda: [proxy.pid, app.pid, *[c.pid for c in psutil.Process(app.pid).children(recursive=True)]]
    threading.Thread(target=sample_connections, args=(pids,), daemon=True).start()
    try:
        if window is None:
            return
        until(lambda: 'status_bar.text' in {e.element_info.automation_id for e in window.descendants()}, 40)
        time.sleep(8)
        note('status bar', status=read(window, 'status_bar.text'), file=snap('start'))
        window.child_window(auto_id='sidebar.item.meta').click_input()
        time.sleep(2)
        note('meta screen', file=snap('meta-screen'))
        # Each order is used once: a refused order is marked in the fake sheet and would not be sent again.
        send_and_show(window, '91001,0', 'refuse', 'refuse')
        send_and_show(window, '91003,0', 'down', 'down')
        control(meta='accept', google='ok', sheets='ok')
        window.child_window(auto_id='meta.send').click_input()
        time.sleep(1)
        until(lambda: 'Enviado' in read(window, 'meta.notice'), 30)
        time.sleep(1.5)
        note('down then retry with Meta accepting', notice=read(window, 'meta.notice'), file=snap('retry-accepted'))
        send_and_show(window, '91007,0', 'drop', 'drop')
        send_and_show(window, '91008,0', 'auth', 'auth')
        (OUT / 'ui-texts.json').write_text(json.dumps(texts(window), ensure_ascii=False, indent=1), encoding='utf-8')
    finally:
        sampling.set()
        subprocess.run(['taskkill', '/F', '/IM', f'{NAME}.exe'], capture_output=True)
        time.sleep(1)
        proxy.terminate()
        flows = WORK / 'flows.jsonl'
        if flows.exists():
            (OUT / 'flows.jsonl').write_bytes(flows.read_bytes())
        data = pathlib.Path.home() / '.mariacacau' / 'logs.log'
        if data.exists():
            (OUT / 'app-logs.log').write_bytes(data.read_bytes())
        (OUT / 'non-loopback-peers.json').write_text(json.dumps(sorted(peers), indent=1))
        (OUT / 'run-log.json').write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding='utf-8')
        print('non-loopback peers seen:', sorted(peers), flush=True)


main()
