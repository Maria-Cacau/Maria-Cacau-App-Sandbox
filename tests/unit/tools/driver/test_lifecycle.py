"""Ciclo de vida da sessão: abrir o app isolado, ver o estado e fechar.

Cenários:
- o processo sobe com o ambiente isolado (HOME e temporários na pasta da sessão, offscreen, chaveiro que falha, ambiente
  de teste), a partir da raiz do repositório, com o perfil de sandbox gravado na sessão;
- `open` volta quando o app responde pronto e devolve o estado;
- `open` numa sessão já aberta é erro; numa sessão cujo app morreu, limpa e abre;
- falha ao abrir (o app encerra, ou não fica pronto a tempo) limpa a pasta e diz o motivo, com o fim do log;
- `state` de sessão morta remove a pasta; `close` pede para encerrar e remove a pasta, e sessão inexistente devolve falso;
- processo que reaproveitou o número do app morto nunca é encerrado.
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from tools.driver import isolation, lifecycle, session
from tools.driver.protocol import Command, DriverError


@pytest.fixture(autouse=True)
def temp_root(monkeypatch: pytest.MonkeyPatch):
    root = Path(tempfile.mkdtemp(prefix="t"))
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(root))
    yield root
    session.remove(root)


class FakeProcess:
    """Processo do app que o `open` lançou."""

    pid = 2**22 + 777

    def __init__(self, exit_code: int | None = None) -> None:
        self.returncode = exit_code
        self.killed = False

    def poll(self) -> int | None:
        return self.returncode

    def wait(self, timeout: float) -> int:
        return self.returncode or 0

    def kill(self) -> None:
        self.killed = True


class FakeLaunch:
    """Troca `subprocess.Popen` e as chamadas ao app: guarda o que foi lançado e responde o estado."""

    def __init__(self, process: FakeProcess, ready: bool = True) -> None:
        self.process = process
        self.ready = ready
        self.popen: dict = {}
        self.calls: list[Command] = []

    def popen_call(self, argv, **options):
        self.popen = {"argv": argv, **options}
        directory = Path(argv[argv.index("--session-dir") + 1])
        (directory / "app.log").write_text("linha 1\nlinha 2\nErro: falhou ao abrir\n")
        return self.process

    def call(self, directory: Path, command: Command, patience: float, **arguments):
        self.calls.append(command)
        if command is Command.STATUS and self.ready:
            return {"ready": True, "window": [1240, 800], "pending": 0, "dialog": None, "uptime": 1.0}
        raise DriverError("sem resposta")


@pytest.fixture
def launch(monkeypatch: pytest.MonkeyPatch):
    def install(process: FakeProcess, ready: bool = True) -> FakeLaunch:
        fake = FakeLaunch(process, ready)
        monkeypatch.setattr(subprocess, "Popen", fake.popen_call)
        monkeypatch.setattr(lifecycle, "call", fake.call)
        alive = lambda pid, *_: pid == FakeProcess.pid and fake.process.returncode is None
        monkeypatch.setattr(session, "pid_alive", alive)
        monkeypatch.setattr(session, "runs_session", lambda meta, _: alive(meta.pid))
        monkeypatch.setattr(lifecycle, "_POLL", 0.01)
        return fake

    return install


class TestOpenSession:
    def test_launches_the_isolated_process_from_the_repository_root(self, launch):
        # Given
        fake = launch(FakeProcess())

        # When
        state = lifecycle.open_session("um", timeout=2)

        # Then
        directory = session.session_dir("um")
        assert state.alive and state.pid == FakeProcess.pid and state.data["window"] == [1240, 800]
        argv = fake.popen["argv"]
        assert argv[-3:] == ["tools.driver.runner", "--session-dir", str(directory)]
        assert fake.popen["cwd"] == Path(lifecycle.__file__).resolve().parents[2]
        environment = fake.popen["env"]
        assert environment["HOME"] == str(directory / "home")
        assert environment["MC_ENVIRONMENT"] == "test" and environment["QT_QPA_PLATFORM"] == "offscreen"
        assert environment["PYTHON_KEYRING_BACKEND"] == isolation.KEYRING_BACKEND
        assert (directory / "home").is_dir() and (directory / "tmp").is_dir()
        assert "(deny network-outbound (remote ip))" in (directory / "isolation.sb").read_text()

    @pytest.mark.skipif(sys.platform != "darwin", reason="o sandbox-exec só existe no macOS")
    def test_macos_runs_inside_sandbox_exec(self, launch):
        # Given
        fake = launch(FakeProcess())

        # When
        lifecycle.open_session("um", timeout=2)

        # Then
        argv = fake.popen["argv"]
        assert argv[:2] == ["sandbox-exec", "-f"] and argv[2].endswith("isolation.sb")

    @pytest.mark.skipif(sys.platform == "darwin", reason="no macOS o app sempre roda sob o sandbox-exec")
    def test_other_systems_run_without_sandbox_exec(self, launch):
        # Given
        fake = launch(FakeProcess())

        # When
        lifecycle.open_session("um", timeout=2)

        # Then
        assert fake.popen["argv"][0] == sys.executable

    def test_open_session_already_open_is_an_error(self, launch):
        # Given
        launch(FakeProcess())
        lifecycle.open_session("um", timeout=2)

        # When / Then
        with pytest.raises(DriverError, match="já está aberta"):
            lifecycle.open_session("um", timeout=2)

    def test_dead_session_is_cleaned_and_reopened(self, launch):
        # Given
        directory = session.create("um")
        session.write_meta(directory, session.SessionMeta(2**22 + 1, "x", 0.0))
        (directory / "resto").write_text("x")
        launch(FakeProcess())

        # When
        state = lifecycle.open_session("um", timeout=2)

        # Then
        assert state.alive and not (directory / "resto").exists()

    def test_process_that_exits_cleans_the_directory_and_shows_the_log_tail(self, launch):
        # Given
        launch(FakeProcess(exit_code=3))

        # When / Then
        with pytest.raises(DriverError, match=r"código 3.*Erro: falhou ao abrir"):
            lifecycle.open_session("um", timeout=2)
        assert not session.session_dir("um").exists()

    def test_process_that_never_gets_ready_is_killed_and_cleaned(self, launch):
        # Given
        launch(FakeProcess(), ready=False)

        # When / Then
        with pytest.raises(DriverError, match="não terminou de iniciar"):
            lifecycle.open_session("um", timeout=0.2)
        assert not session.session_dir("um").exists()


class TestSessionState:
    def test_state_of_a_missing_session(self):
        # When / Then
        assert lifecycle.state("um") == lifecycle.State("um", False)

    def test_state_of_a_dead_session_removes_its_directory(self, monkeypatch: pytest.MonkeyPatch):
        # Given
        directory = session.create("um")
        session.write_meta(directory, session.SessionMeta(2**22 + 1, "x", 0.0))

        # When
        state = lifecycle.state("um")

        # Then
        assert not state.alive and not directory.exists()

    def test_close_asks_the_app_to_quit_and_removes_the_directory(self, launch, monkeypatch: pytest.MonkeyPatch):
        # Given
        fake = launch(FakeProcess())
        lifecycle.open_session("um", timeout=2)

        def quit_app(directory, command, patience, **arguments):
            fake.calls.append(command)
            fake.process.returncode = 0
            return {}

        monkeypatch.setattr(lifecycle, "call", quit_app)

        # When
        closed = lifecycle.close_session("um")

        # Then
        assert closed and Command.QUIT in fake.calls
        assert not session.session_dir("um").exists()

    def test_close_of_a_missing_session_is_false(self):
        # When / Then
        assert lifecycle.close_session("um") is False

    def test_close_never_stops_a_process_that_reused_the_number(self, monkeypatch: pytest.MonkeyPatch):
        """O número guardado passou a ser de outro programa: só a pasta da sessão sai."""
        # Given
        directory = session.create("default")
        session.write_meta(directory, session.SessionMeta(os.getpid(), "s", 0.0))
        stopped: list[tuple] = []
        monkeypatch.setattr(os, "kill", lambda pid, number: stopped.append((pid, number)) if number else None)

        # When
        closed = lifecycle.close_session("default")

        # Then
        assert closed
        assert stopped == []
        assert not directory.exists()
