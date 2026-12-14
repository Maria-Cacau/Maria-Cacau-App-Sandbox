"""Windows driver for the INSTALLED app: install, launch with fake data, capture the window, read it through UI Automation."""

import ctypes
import os
import pathlib
import re
import subprocess
import threading
import time
from collections.abc import Callable
from ctypes import wintypes

import psutil
from PIL import Image, ImageGrab
from pywinauto import Desktop, keyboard, mouse

user32 = ctypes.windll.user32
user32.SetProcessDPIAware()

NAME = 'MC Consultas'
EXE = pathlib.Path(os.environ.get('LOCALAPPDATA', '.')) / 'Programs' / NAME / f'{NAME}.exe'
DWMWA_EXTENDED_FRAME_BOUNDS = 9
SW_MAXIMIZE = 3
GIF_WIDTH = 960


def kill_app() -> None:
    subprocess.run(['taskkill', '/F', '/IM', f'{NAME}.exe'], capture_output=True)
    until(lambda: not any(p.info['name'] == f'{NAME}.exe' for p in psutil.process_iter(['name'])), 15)


def until(condition: Callable[[], object], seconds: float = 20, step: float = 0.5) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        try:
            if condition():
                return True
        except Exception:
            pass
        time.sleep(step)
    return False


def install(installer: pathlib.Path) -> None:
    """Silent per-user install; the installer starts the app at the end, which is killed."""
    subprocess.run([str(installer), '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'], timeout=300, check=True)
    time.sleep(5)
    kill_app()
    if not EXE.is_file():
        raise RuntimeError(f'installer finished but {EXE} does not exist')


class Recorder:
    """Records the app window into a GIF; equal consecutive frames collapse into one with the summed duration."""

    def __init__(self, bounds: Callable[[], tuple[int, int, int, int]]) -> None:
        self.bounds, self.frames, self.times = bounds, [], []
        self.stop_flag = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self.thread.start()

    def _run(self) -> None:
        last = b''
        while not self.stop_flag.is_set():
            try:
                image = ImageGrab.grab(bbox=self.bounds())
                image = image.resize((GIF_WIDTH, image.height * GIF_WIDTH // image.width), Image.LANCZOS)
                data = image.tobytes()
                if data != last:
                    self.frames.append(image.quantize(colors=128, dither=Image.Dither.NONE))
                    self.times.append(time.time())
                    last = data
            except Exception:
                pass
            time.sleep(0.15)

    def save(self, path: pathlib.Path) -> None:
        self.stop_flag.set()
        self.thread.join(10)
        if not self.frames:
            return
        ends = self.times[1:] + [time.time()]
        durations = [int(min(end - start, 2.0) * 1000) for start, end in zip(self.times, ends)]
        self.frames[0].save(path, save_all=True, append_images=self.frames[1:], duration=durations, loop=0)


class App:
    def __init__(self) -> None:
        self.window = None
        self.pid = 0

    def launch(self) -> None:
        kill_app()
        process = subprocess.Popen([str(EXE)], env=dict(os.environ, MC_ENVIRONMENT='test'))
        self.pid = process.pid

        def attach() -> bool:
            for candidate in Desktop(backend='uia').windows():
                if candidate.element_info.process_id == self.pid and candidate.window_text():
                    self.window = Desktop(backend='uia').window(handle=candidate.handle)
                    return True
            return False

        if not until(attach, 60):
            raise RuntimeError('the app window did not appear in 60 s')
        user32.ShowWindow(self.window.handle, SW_MAXIMIZE)
        time.sleep(3)
        if not until(lambda: 'Planilha selecionada' in self.text_of('status_bar.text'), 60):
            raise RuntimeError(f'the fake sheet did not load: {self.text_of("status_bar.text")!r}')

    def bounds(self) -> tuple[int, int, int, int]:
        """Visible rectangle of the app window (no invisible resize border, no taskbar), clamped to the screen."""
        rect = wintypes.RECT()
        ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(self.window.handle), DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(rect), ctypes.sizeof(rect))
        width, height = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        return max(rect.left, 0), max(rect.top, 0), min(rect.right, width), min(rect.bottom, height)

    def park_mouse(self) -> None:
        """Moves the pointer to the title bar so no control shows a hover state in the capture."""
        left, top, right, _ = self.bounds()
        user32.SetCursorPos((left + right) // 2, top + 12)
        time.sleep(0.4)

    def shot(self, path: pathlib.Path) -> tuple[int, int]:
        try:
            user32.SetForegroundWindow(self.window.handle)
        except Exception:
            pass
        self.park_mouse()
        image = ImageGrab.grab(bbox=self.bounds())
        image.save(path)
        return image.size

    def find(self, auto_id: str, timeout: float = 15):
        element = self.window.child_window(auto_id=auto_id)
        element.wait('exists', timeout=timeout)
        return element

    def text_of(self, auto_id: str) -> str:
        return self.find(auto_id).window_text()

    def ids(self) -> set[str]:
        return {e.element_info.automation_id for e in self.window.descendants()}

    def screen_ids(self, key: str) -> set[str]:
        return {i for i in self.ids() if i.startswith(f'{key}.')}

    def elements(self, prefix: str) -> list:
        return [e for e in self.window.descendants() if e.element_info.automation_id.startswith(prefix)]

    def rect_of(self, auto_id: str) -> list[int]:
        """Rectangle of a control relative to the captured window image, for masks."""
        left, top, _, _ = self.bounds()
        r = self.find(auto_id).rectangle()
        return [r.left - left, r.top - top, r.right - left, r.bottom - top]

    def dialogs(self) -> list[str]:
        """Texts of every other top-level window of the app process (modal dialogs are separate windows)."""
        found = []
        for top in Desktop(backend='uia').windows():
            if top.element_info.process_id == self.pid and top.handle != self.window.handle:
                found.append(' | '.join(filter(None, [top.window_text()] + [e.window_text() for e in top.descendants()])))
        return found

    def read_date(self, auto_id: str) -> str:
        """The date a date field shows, as read through UI Automation."""
        field = self.find(auto_id)
        candidates = [field.window_text()]
        for getter in (lambda: field.get_value(), lambda: field.iface_value.CurrentValue, lambda: field.legacy_properties().get('Value', ''),
                       lambda: ' '.join(e.window_text() for e in field.descendants())):
            try:
                candidates.append(str(getter()))
            except Exception:
                pass
        for text in candidates:
            match = re.search(r'\d{2}/\d{2}/\d{4}', text or '')
            if match:
                return match.group(0)
        raise RuntimeError(f'cannot read a date from {auto_id}: {candidates}')

    def blur(self) -> None:
        """Clicks an empty spot of the page so no field keeps focus (no blinking caret in the capture)."""
        left, top, _, _ = self.bounds()
        mouse.click(coords=(left + 1000, top + 100))
        time.sleep(0.4)

    def set_date(self, auto_id: str, value: str) -> None:
        """Pastes a dd/mm/yyyy date into a date field (typing only edits the clicked section) and reads it back."""
        subprocess.run(['clip'], input=value.encode('ascii'), check=True)
        self.find(auto_id).click_input()
        keyboard.send_keys('^a^v')
        time.sleep(0.5)
        self.blur()
        shown = self.read_date(auto_id)
        if shown != value:
            raise RuntimeError(f'{auto_id} shows {shown} after pasting {value}')

    def until(self, condition: Callable[[], object], seconds: float = 20) -> bool:
        return until(condition, seconds)

    def kill(self) -> None:
        kill_app()
