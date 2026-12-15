"""Ciclo de vida da sessão no lado do cliente: abrir o app isolado, ver o estado e fechar."""

import os
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from . import data_mode, isolation, session, source
from .client import call
from .protocol import Command, DriverError

OPEN_TIMEOUT = 90.0
CLOSE_TIMEOUT = 10.0
_POLL = 0.1
_LOG = "app.log"
_REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class State:
    name: str
    alive: bool
    pid: int | None = None
    data: dict | None = None


def state(name: str) -> State:
    """Estado da sessão. Pasta cujo app morreu é removida: o estado reportado é `alive=False`."""
    directory = session.session_dir(name)
    if not directory.exists():
        return State(name, False)
    meta = session.read_meta(directory)
    if meta is None or not session.runs_session(meta, directory):
        session.remove(directory)
        return State(name, False, meta.pid if meta else None)
    try:
        return State(name, True, meta.pid, call(directory, Command.STATUS, 5))
    except DriverError:
        return State(name, True, meta.pid, None)


def _launch(directory: Path, real_dir: Path | None = None, app_dir: Path | None = None) -> subprocess.Popen:
    isolation.prepare_directories(directory)
    profile = directory / "isolation.sb"
    profile.write_text(isolation.sandbox_profile(isolation.real_homes(), real_dir, isolation.canary_path(directory)))
    argv = [sys.executable, "-m", "tools.driver.runner", "--session-dir", str(directory)]
    if app_dir is not None:
        argv += ["--source", str(app_dir)]
    options: dict = {"start_new_session": True} if sys.platform != "win32" else {
        "creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    }
    with open(directory / _LOG, "wb") as log:
        return subprocess.Popen(
            isolation.wrap_command(argv, profile),
            cwd=_REPO_ROOT,
            env=isolation.build_environment(os.environ, directory, real_dir),
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            **options,
        )


def _log_tail(directory: Path) -> str:
    try:
        lines = (directory / _LOG).read_text(errors="replace").strip().splitlines()
    except OSError:
        return ""
    return " | ".join(lines[-3:])


def open_session(name: str, timeout: float = OPEN_TIMEOUT, real: bool = False, app: str | None = None) -> State:
    """Sobe o app isolado e só volta quando a inicialização terminou. Sessão já aberta é erro;
    sessão cujo app morreu é limpa e recriada. Com `real`, o app lê os dados reais da máquina, só para leitura;
    o modo vale pela sessão toda. Com `app`, roda o app daquela pasta (outro worktree) com este driver, só nos dados
    fictícios."""
    if real and app is not None:
        raise DriverError("--source não vale com --real: a outra versão só roda com dados fictícios.")
    app_dir = source.resolve(app) if app is not None else None
    current = state(name)
    if current.alive:
        raise DriverError(f"A sessão {name!r} já está aberta (pid {current.pid}). Feche com: python -m tools.driver close --session {name}")
    real_dir = data_mode.real_data_dir() if real else None
    if real_dir is not None:
        data_mode.check_real_folder(real_dir)
    directory = session.create(name)
    process = None
    try:
        process = _launch(directory, real_dir, app_dir)
        session.write_meta(directory, session.SessionMeta(process.pid, session.server_name(directory), time.time(), real))
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise DriverError(f"O app encerrou ao abrir (código {process.returncode}): {_log_tail(directory)}")
            try:
                data = call(directory, Command.STATUS, 5)
            except DriverError:
                data = None
            if data and data.get("ready"):
                return State(name, True, process.pid, data)
            time.sleep(_POLL)
        raise DriverError(f"O app não terminou de iniciar em {timeout:.0f}s: {_log_tail(directory)}")
    except BaseException:
        _terminate(directory, process)
        raise


def _terminate(directory: Path, process: subprocess.Popen | None = None) -> None:
    """Mata o app (do `open`, que o lançou, ou lido dos metadados) e remove a pasta."""
    meta = session.read_meta(directory)
    if process is not None:
        pid, running = process.pid, process.poll() is None
    else:
        pid, running = (meta.pid, session.runs_session(meta, directory)) if meta is not None else (0, False)
    if running:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
        if process is not None:
            try:
                process.wait(3)
            except subprocess.TimeoutExpired:
                process.kill()
        elif not _wait_exit(pid, 3):
            os.kill(pid, getattr(signal, "SIGKILL", signal.SIGTERM))
    session.remove(directory)


def _wait_exit(pid: int, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not session.pid_alive(pid):
            return True
        time.sleep(_POLL)
    return not session.pid_alive(pid)


def is_real(name: str) -> bool:
    """Se a sessão aberta usa os dados reais."""
    meta = session.read_meta(session.session_dir(name))
    return meta is not None and meta.real


def close_session(name: str) -> bool:
    """Encerra o app pelo caminho normal e remove a pasta; devolve `False` se a sessão não existia."""
    directory = session.session_dir(name)
    if not directory.exists():
        return False
    meta = session.read_meta(directory)
    if meta is not None and session.runs_session(meta, directory):
        try:
            call(directory, Command.QUIT, 5)
        except DriverError:
            pass
        if not _wait_exit(meta.pid, CLOSE_TIMEOUT):
            _terminate(directory)
    session.remove(directory)
    return True
