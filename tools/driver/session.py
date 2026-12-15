"""Pasta de uma sessão do driver: só do usuário, com o endereço do socket e o pid do app."""

import getpass
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

from .protocol import DriverError

DEFAULT_NAME = "default"
SOCKET_FILE = "s.sock"
_META_FILE = "session.json"
_NAME = re.compile(r"[a-z0-9_-]{1,16}")
_SOCKET_PATH_LIMIT = 100


@dataclass(frozen=True)
class SessionMeta:
    pid: int
    server: str
    started: float
    real: bool = False


def validate_name(name: str) -> str:
    if not _NAME.fullmatch(name):
        raise DriverError(f"Nome de sessão inválido: {name!r}. Use até 16 caracteres de [a-z0-9_-].")
    return name


def _owner() -> str:
    return str(os.getuid()) if hasattr(os, "getuid") else getpass.getuser()


def _secure(path: Path) -> None:
    """Cria a pasta com permissão só do dono; pasta de outro usuário é recusada."""
    if path.is_symlink():
        raise DriverError(f"A pasta {path} é um atalho. Remova-o.")
    path.mkdir(mode=0o700, exist_ok=True, parents=True)
    if hasattr(os, "getuid"):
        if path.stat().st_uid != os.getuid():
            raise DriverError(f"A pasta {path} pertence a outro usuário. Remova-a ou use outra.")
        path.chmod(0o700)


def sessions_root(name: str) -> Path:
    """Raiz das sessões. O caminho do socket local tem limite de ~104 caracteres no macOS: se o
    diretório temporário for longo demais, usa `/tmp`."""
    root = Path(tempfile.gettempdir()) / f"mcdriver-{_owner()}"
    if sys.platform != "win32" and len(str(root / name / SOCKET_FILE)) > _SOCKET_PATH_LIMIT:
        root = Path("/tmp") / f"mcdriver-{_owner()}"
    return root


def session_dir(name: str) -> Path:
    return sessions_root(validate_name(name)) / name


def create(name: str) -> Path:
    """Cria a pasta da sessão (e a raiz) com permissão 0700; falha se a sessão já existe."""
    directory = session_dir(name)
    _secure(directory.parent)
    try:
        directory.mkdir(mode=0o700)
    except FileExistsError:
        raise DriverError(f"A sessão {name!r} já existe.") from None
    _secure(directory)
    return directory


def server_name(directory: Path) -> str:
    """Endereço do `QLocalServer`: o caminho do socket onde há sockets de arquivo, e um nome de pipe no Windows."""
    if sys.platform == "win32":
        return f"mcdriver-{_owner()}-{directory.name}"
    return str(directory / SOCKET_FILE)


def write_meta(directory: Path, meta: SessionMeta) -> None:
    (directory / _META_FILE).write_text(json.dumps(asdict(meta)))


def read_meta(directory: Path) -> SessionMeta | None:
    """`None` quando a pasta não tem metadados legíveis (sessão ainda sendo criada ou corrompida)."""
    try:
        return SessionMeta(**json.loads((directory / _META_FILE).read_text()))
    except (OSError, ValueError, TypeError):
        return None


def _process_times(pid: int) -> tuple[float, int] | None:
    """Quando o processo nasceu, em segundos desde a época, e o registro de quando terminou, zero enquanto
    vive (só Windows): um processo encerrado continua existindo enquanto alguém o mantém aberto."""
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32")
    kernel.OpenProcess.restype = wintypes.HANDLE
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        return None
    times = [wintypes.FILETIME() for _ in range(4)]
    read = kernel.GetProcessTimes(wintypes.HANDLE(handle), *map(ctypes.byref, times))
    kernel.CloseHandle(wintypes.HANDLE(handle))
    if not read:
        return None
    created, ended = ((time.dwHighDateTime << 32) + time.dwLowDateTime for time in times[:2])
    return created / 1e7 - 11_644_473_600, ended


def pid_alive(pid: int) -> bool:
    if sys.platform == "win32":
        times = _process_times(pid)
        return times is not None and times[1] == 0
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def runs_session(meta: SessionMeta, directory: Path) -> bool:
    """Se o processo é mesmo o app desta sessão: o sistema reaproveita o número de um processo que
    morreu, e encerrar pelo número sozinho poderia atingir outro programa. No Windows decide a hora em
    que ele nasceu: quem herdou o número nasceu depois da sessão."""
    if not pid_alive(meta.pid):
        return False
    if sys.platform == "win32":
        times = _process_times(meta.pid)
        return times is not None and times[0] <= meta.started
    query = ["ps", "-ww", "-o", "command=", "-p", str(meta.pid)]
    try:
        command = subprocess.run(query, check=False, capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return False
    return "tools.driver.runner" in command and str(directory) in command


def remove(directory: Path) -> None:
    shutil.rmtree(directory, ignore_errors=True)
