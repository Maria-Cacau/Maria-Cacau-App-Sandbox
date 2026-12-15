"""Processo do app: confere o isolamento, sobe o app, a janela de 1240x800 e o servidor do driver.

Entrada: `python -m tools.driver.runner --session-dir <pasta>`; quem inicia é o `open`, sempre sob o
perfil de sandbox. Nada de `maria_cacau` é importado antes de o isolamento ser conferido."""

import argparse
import os
import sys
from functools import partial
from pathlib import Path

from . import data_mode, isolation, output_guard, session, source
from .actions import WINDOW_SIZE, Driver
from .files import FileAnswers
from .network import NetworkCommands, flask_route_exists
from .patching import Patches
from .protocol import DriverError
from .server import DriverServer
from .traffic import Traffic
from .waiting import RequestTracker, Settler


def _check_isolation(directory: Path) -> None:
    problems = isolation.violations(os.environ, directory)
    real = data_mode.real_dir_of(os.environ) is not None
    if sys.platform == "darwin" and real and not isolation.write_denied(isolation.canary_path(directory)):
        problems.append("o sandbox do macOS não está ativo (escrita permitida onde o perfil a nega)")
    elif sys.platform == "darwin" and not real and not isolation.sandbox_active():
        problems.append("o sandbox do macOS não está ativo (rede IP de saída permitida)")
    if problems:
        raise DriverError("Isolamento incompleto, o app não sobe: " + "; ".join(problems) + ".")


def _size(window) -> None:
    """Zera o mínimo que o app define (a janela original abre maximizada na tela) e fixa o tamanho."""
    window.setMinimumSize(0, 0)
    window.showNormal()
    window.resize(*WINDOW_SIZE)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--session-dir", required=True, type=Path)
    parser.add_argument("--source", type=Path, help="raiz de outro worktree cujo app roda com este driver")
    arguments = parser.parse_args(argv)
    directory = arguments.session_dir
    real_dir = data_mode.real_dir_of(os.environ)
    try:
        _check_isolation(directory)
        if real_dir is not None:
            data_mode.install_locks(real_dir, directory)
        if arguments.source is not None:
            source.use(arguments.source)
    except DriverError as error:
        print(error, file=sys.stderr)
        return 2

    from PyQt6.QtWidgets import QApplication

    from maria_cacau.app import AppCoordinator
    from maria_cacau.app.window import MainWindow
    from maria_cacau.backend._server import _app
    from maria_cacau.core.bus import bus
    from maria_cacau.core.network import HTTPRequest, HTTPResponse, override
    from maria_cacau.core.network._config import get_client

    from .locate import dialog_title, modal_dialog

    if arguments.source is not None:
        try:
            source.check(arguments.source)
        except DriverError as error:
            print(error, file=sys.stderr)
            return 2

    app = QApplication(sys.argv[:1])
    coordinator = AppCoordinator(app)
    window = next(w for w in app.topLevelWidgets() if isinstance(w, MainWindow))
    coordinator.launch()
    traffic = Traffic(get_client(), HTTPRequest, HTTPResponse)
    override(traffic)
    tracker = RequestTracker(bus.request_started, bus.request_finished)
    network = NetworkCommands(traffic, flask_route_exists(_app))
    files = FileAnswers()
    files.install(Patches())
    driver = Driver(
        window, tracker, Settler(tracker, modal_dialog, dialog_title), network, app.quit,
        partial(output_guard.refuse_output, real_dir=real_dir) if real_dir is not None else None, files,
    )
    server = DriverServer(
        session.server_name(directory),
        driver.handle,
        app.quit,
    )

    def initialized() -> None:
        _size(window)
        driver.ready = True

    bus.app_init_finished.connect(initialized)
    server.start()
    if real_dir is None:
        data_mode.prepare_data()
    status = app.exec()
    server.stop()
    session.remove(directory)
    return status


if __name__ == "__main__":
    sys.exit(main())
