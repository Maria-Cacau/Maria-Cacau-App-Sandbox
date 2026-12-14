"""Instala a versão antiga, deixa o app se atualizar sozinho e confere cada etapa no Windows."""

import functools
import http.server
import json
import os
import pathlib
import subprocess
import sys
import threading
import time
import winreg

from PIL import Image, ImageGrab

OLD, RELEASE, REPORT, OLD_V, NEW_V = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3]), sys.argv[4], sys.argv[5]
REPORT.mkdir(parents=True, exist_ok=True)
NAME = 'MC Consultas'
DIR = pathlib.Path(os.environ['LOCALAPPDATA']) / 'Programs' / NAME
EXE = DIR / f'{NAME}.exe'
DATA = pathlib.Path.home() / '.mariacacau'
results: list[tuple[bool, str, str]] = []


class Recorder:
    """Grava a tela num GIF; quadros iguais viram um só, com a duração somada."""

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
        ends = self.times[1:] + [time.time()]
        # Esperas longas sem mudança na tela não precisam durar o tempo real.
        durations = [int(min(end - start, 2.0) * 1000) for start, end in zip(self.times, ends)]
        self.frames[0].save(REPORT / name, save_all=True, append_images=self.frames[1:], duration=durations, loop=0)


recorder = Recorder()


def check(name: str, ok: object, info: object = '') -> bool:
    results.append((bool(ok), name, str(info)))
    print('PASS' if ok else 'FAIL', name, info, flush=True)
    return bool(ok)


def until(condition, seconds: float) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        if condition():
            return True
        time.sleep(0.5)
    return bool(condition())


def ps(command: str) -> str:
    return subprocess.run(['powershell', '-NoProfile', '-Command', command], capture_output=True, text=True).stdout.strip()


def shot(name: str) -> None:
    path = REPORT / f'{name}.png'
    ps('Add-Type -AssemblyName System.Windows.Forms,System.Drawing;'
       '$b=[System.Windows.Forms.Screen]::PrimaryScreen.Bounds;$i=New-Object System.Drawing.Bitmap $b.Width,$b.Height;'
       '$g=[System.Drawing.Graphics]::FromImage($i);$g.CopyFromScreen($b.Location,[System.Drawing.Point]::Empty,$b.Size);'
       f"$i.Save('{path}')")


def processes() -> list[str]:
    return [p for p in ps(f"(Get-Process -Name '{NAME}' -ErrorAction SilentlyContinue).Id").split() if p]


def window_title() -> str:
    return ps(f"(Get-Process -Name '{NAME}' -ErrorAction SilentlyContinue | Where-Object MainWindowTitle).MainWindowTitle")


def registered() -> dict:
    root = r'Software\Microsoft\Windows\CurrentVersion\Uninstall'
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, root) as key:
        for i in range(winreg.QueryInfoKey(key)[0]):
            with winreg.OpenKey(key, winreg.EnumKey(key, i)) as item:
                try:
                    if winreg.QueryValueEx(item, 'DisplayName')[0].startswith(NAME):
                        return {n: winreg.QueryValueEx(item, n)[0] for n in ('DisplayVersion', 'UninstallString')}
                except FileNotFoundError:
                    continue
    return {}


def close_app() -> None:
    """Pede o fechamento pela janela, como o usuário; só força se o app não sair."""
    subprocess.run(['taskkill', '/IM', f'{NAME}.exe'], capture_output=True)
    if not until(lambda: not processes(), 20):
        check('app fecha quando pedido', False)
        subprocess.run(['taskkill', '/F', '/IM', f'{NAME}.exe'], capture_output=True)


def log_text() -> str:
    file = DATA / 'logs.log'
    return file.read_text(encoding='utf-8', errors='replace') if file.exists() else ''


class Server:
    """Faz o papel das releases do GitHub."""

    def __init__(self) -> None:
        self.paths: list[str] = []
        outer = self

        class Handler(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *args: object) -> None:
                outer.paths.append(self.path)

            def copyfile(self, source, outputfile) -> None:
                """O arquivo da versão sai aos poucos, em uns 12 s, para a barra de progresso aparecer."""
                if not self.path.endswith('.zip'):
                    return super().copyfile(source, outputfile)
                data = source.read()
                step = len(data) // 60 + 1
                for start in range(0, len(data), step):
                    outputfile.write(data[start:start + step])
                    time.sleep(0.2)

        handler = functools.partial(Handler, directory=str(RELEASE))
        self.http = http.server.ThreadingHTTPServer(('127.0.0.1', 8765), handler)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()


def main() -> None:
    # 1. instalar a versão antiga e abrir (sem servidor: nada a oferecer)
    code = subprocess.run([str(OLD), '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', f'/LOG={REPORT / "install-old.log"}'], timeout=300).returncode
    check('instalador termina com sucesso', code == 0, code)
    check('instala por usuário', EXE.is_file(), DIR)
    check('registrado com a versão antiga', registered().get('DisplayVersion') == OLD_V, registered())
    menu = pathlib.Path(os.environ['APPDATA']) / r'Microsoft\Windows\Start Menu\Programs' / f'{NAME}.lnk'
    check('atalho no Menu Iniciar', menu.is_file())
    check('fonte de ícones do design system no app', any(DIR.rglob('mc-icons.ttf')))
    check('app abre com a janela', until(lambda: NAME in window_title(), 60), window_title())
    time.sleep(8)
    check('app continua aberto', bool(processes()))
    shot('1-versao-antiga-aberta')
    close_app()

    # 2. abrir com a versão nova publicada: pop-up, download e "pronta"
    server = Server()
    recorder.thread.start()
    subprocess.Popen([str(EXE)])
    until(lambda: NAME in window_title(), 60)
    time.sleep(4)
    shot('2-popup-versao-nova')
    ready = DATA / 'updates' / 'release.json'
    check('baixa e confere a versão nova', until(ready.is_file, 120), server.paths)
    time.sleep(3)
    shot('3-pronta-no-rodape')
    close_app()

    # 3. reabrir: pop-up de pronta, instala e volta na versão nova
    downloads = sum('.zip' in p for p in server.paths)
    subprocess.Popen([str(EXE)])
    until(lambda: NAME in window_title(), 60)
    time.sleep(4)
    shot('4-popup-pronta')
    time.sleep(4)
    shot('5-instalando')
    check('atualiza para a versão nova', until(lambda: registered().get('DisplayVersion') == NEW_V, 120), registered())
    check('abre sozinho na versão nova', until(lambda: NAME in window_title(), 90), processes())
    check('não baixou de novo', sum('.zip' in p for p in server.paths) == downloads, downloads)
    check('um registro só, na mesma pasta', EXE.is_file())
    check('apaga o instalador baixado', until(lambda: not (DATA / 'updates').exists(), 30))
    time.sleep(6)
    shot('6-versao-nova-aberta')
    check('versão do executável', ps(f"(Get-Item '{EXE}').VersionInfo.ProductVersion").startswith(NEW_V), ps(f"(Get-Item '{EXE}').VersionInfo.ProductVersion"))
    close_app()

    recorder.save('atualizacao.gif')

    # 4. manifesto adulterado: versão maior, assinatura que não vale mais
    manifest = RELEASE / 'latest.json'
    tampered = json.loads(manifest.read_text(encoding='utf-8'))
    tampered['version'] = '99.0.0'
    manifest.write_text(json.dumps(tampered), encoding='utf-8')
    before = sum('.zip' in p for p in server.paths)
    subprocess.Popen([str(EXE)])
    until(lambda: NAME in window_title(), 60)
    time.sleep(12)
    shot('7-manifesto-adulterado')
    check('recusa manifesto adulterado', sum('.zip' in p for p in server.paths) == before and 'assinado' in log_text())
    close_app()

    # 5. desinstalar
    uninstall = registered().get('UninstallString', '').strip('"')
    subprocess.run([uninstall, '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'], timeout=120)
    check('desinstala', until(lambda: not EXE.exists() and not registered(), 60))
    check('mantém os dados do usuário', (DATA / 'logs.log').exists())


try:
    main()
except Exception as error:
    check('roteiro completo', False, repr(error))
    shot('erro')
finally:
    if recorder.thread.is_alive():
        recorder.save('atualizacao.gif')
    (REPORT / 'logs.log').write_text(log_text(), encoding='utf-8')
    update_log = DATA / 'update-install.log'
    if update_log.exists():
        (REPORT / 'update-install.log').write_bytes(update_log.read_bytes())
    passed = sum(ok for ok, _, _ in results)
    (REPORT / 'summary.json').write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'{passed}/{len(results)}')
    sys.exit(0 if passed == len(results) else 1)
