"""Partida do processo do app: o que o `runner` liga ao driver antes de receber comandos.

O app, o Qt e o servidor são dublês; o `Driver` é o de verdade, e os comandos chegam pelo mesmo ponto de entrada do
servidor.

Cenários:
- nos dados reais, o driver recusa gravar dentro de um repositório git mesmo que o cliente não confira; nos fictícios
  não há essa recusa;
- a resposta preparada com `answer-file` chega à janela de salvar do app;
- com `--source`, a versão é trocada antes de o app ser criado e conferida em seguida; versão incompatível impede o app
  de subir e diz o motivo; sem `--source` nada disso acontece.
"""

import importlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtWidgets import QFileDialog

from tools.driver import data_mode, isolation, lifecycle, runner, source
from tools.driver.protocol import DriverError

_REPOSITORY_ROOT = Path(lifecycle.__file__).resolve().parents[2]
_USER = {"USERNAME": "teste"}


class FakeBus(QObject):
    app_init_finished = pyqtSignal()
    request_started = pyqtSignal(object)
    request_finished = pyqtSignal(object)


class FakeWindow:
    """Janela principal que aceita os ajustes de tamanho da partida."""

    def setMinimumSize(self, *_size: int) -> None: ...

    def showNormal(self) -> None: ...

    def resize(self, *_size: int) -> None: ...


class Start:
    """Roda o `runner.main` com o app de mentira; `session` age enquanto o app está aberto, e `steps` guarda a ordem
    do que a partida fez."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.steps: list[str] = []
        self.session: Callable[[], None] = lambda: None
        self.handler: Callable[[dict, Callable], None] | None = None

    def run(self, *arguments: str) -> int:
        return runner.main(["--session-dir", str(self.directory), *arguments])

    def send(self, command: str, **arguments: Any) -> dict[str, Any]:
        replies: list[dict[str, Any]] = []
        self.handler({"command": command, "arguments": arguments}, replies.append)
        return replies[0]


@pytest.fixture
def start(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Start:
    start = Start(tmp_path / "sessao")
    start.directory.mkdir()
    window = FakeWindow()

    class FakeApp:
        instance = staticmethod(lambda: None)

        def __init__(self, *_arguments: object) -> None:
            start.steps.append("app")

        def topLevelWidgets(self) -> list[FakeWindow]:
            return [window]

        def quit(self) -> None: ...

        def exec(self) -> int:
            start.session()
            return 0

    class FakeCoordinator:
        def __init__(self, _app: object) -> None: ...

        def launch(self) -> None: ...

    class FakeServer:
        def __init__(self, _address: str, handler: Callable, _on_idle: Callable) -> None:
            start.handler = handler

        def start(self) -> None: ...

        def stop(self) -> None: ...

    monkeypatch.setattr(runner.os, "environ", isolation.build_environment(_USER, start.directory))
    monkeypatch.setattr(runner, "_check_isolation", lambda _directory: None)
    monkeypatch.setattr(runner, "DriverServer", FakeServer)
    monkeypatch.setattr(data_mode, "prepare_data", lambda: None)
    monkeypatch.setattr(data_mode, "install_locks", lambda *_folders: None)
    monkeypatch.setattr("PyQt6.QtWidgets.QApplication", FakeApp)
    monkeypatch.setattr("maria_cacau.app.AppCoordinator", FakeCoordinator)
    monkeypatch.setattr("maria_cacau.app.window.MainWindow", FakeWindow)
    monkeypatch.setattr(importlib.import_module("maria_cacau.core.bus"), "bus", FakeBus())
    monkeypatch.setattr("maria_cacau.core.network.override", lambda _client: None)
    monkeypatch.setattr("maria_cacau.core.network._config.get_client", lambda: None)
    for name in ("getOpenFileName", "getSaveFileName"):
        monkeypatch.setattr(QFileDialog, name, staticmethod(lambda *_arguments: ("janela original", "")))
    return start


class TestRunnerOutputGuard:
    def test_real_mode_refuses_to_write_inside_a_repository(
        self, start: Start, real_dir: Path, monkeypatch: pytest.MonkeyPatch
    ):
        """A recusa é do processo do app: vale mesmo para quem falar direto com o servidor."""
        # Given
        monkeypatch.setattr(runner.os, "environ", isolation.build_environment(_USER, start.directory, real_dir))
        target = str(_REPOSITORY_ROOT / "print.png")
        replies: list[dict[str, Any]] = []
        start.session = lambda: replies.extend([
            start.send("shot", path=target),
            start.send("record", action="start", path=target, caption=None),
            start.send("answer_file", path=target),
        ])

        # When
        code = start.run()

        # Then
        assert code == 0
        assert len(replies) == 3
        assert all("repositório git" in reply["error"] for reply in replies)

    def test_fictitious_mode_has_no_such_refusal(self, start: Start):
        # Given
        replies: list[dict[str, Any]] = []
        start.session = lambda: replies.append(start.send("answer_file", path=str(_REPOSITORY_ROOT / "x.txt")))

        # When
        start.run()

        # Then
        assert "error" not in replies[0]


class TestRunnerFileWindows:
    def test_prepared_answer_reaches_the_window_the_app_opens(self, start: Start, tmp_path: Path):
        # Given
        path = str(tmp_path / "relatorio.txt")
        chosen: list[str] = []

        def session() -> None:
            start.send("answer_file", path=path)
            chosen.append(QFileDialog.getSaveFileName()[0])
            chosen.append(QFileDialog.getSaveFileName()[0])

        start.session = session

        # When
        start.run()

        # Then
        assert chosen == [path, "janela original"]


class TestRunnerSource:
    def test_version_is_swapped_before_the_app_and_then_checked(
        self, start: Start, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        # Given
        monkeypatch.setattr(source, "use", lambda path: start.steps.append(f"use {path}"))
        monkeypatch.setattr(source, "check", lambda path: start.steps.append(f"check {path}"))

        # When
        code = start.run("--source", str(tmp_path))

        # Then
        assert code == 0
        assert start.steps == [f"use {tmp_path}", f"check {tmp_path}", "app"]

    def test_incompatible_version_stops_the_app_and_says_why(
        self, start: Start, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
    ):
        # Given
        def refuse(_path: Path) -> None:
            raise DriverError("A versão não tem o que o driver precisa: bus.")

        monkeypatch.setattr(source, "use", lambda _path: None)
        monkeypatch.setattr(source, "check", refuse)

        # When
        code = start.run("--source", str(tmp_path))

        # Then
        assert code == 2
        assert start.steps == []
        assert "não tem o que o driver precisa" in capsys.readouterr().err

    def test_without_the_option_the_version_is_left_alone(self, start: Start, monkeypatch: pytest.MonkeyPatch):
        # Given
        monkeypatch.setattr(source, "use", lambda path: start.steps.append("use"))
        monkeypatch.setattr(source, "check", lambda path: start.steps.append("check"))

        # When
        start.run()

        # Then
        assert start.steps == ["app"]
