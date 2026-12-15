"""Servidor local do driver e o cliente que fala com ele.

Cenários:
- um pedido JSON recebe a resposta do tratador, com acentos intactos, e o cliente devolve só os dados;
- resposta de erro vira `DriverError` com a mensagem do app;
- linha que não é JSON recebe erro, sem derrubar o servidor;
- enquanto um comando espera, outro pedido é recusado na hora;
- sem pedido por `idle_seconds`, o servidor avisa para encerrar; cada pedido adia o prazo;
- cliente sem sessão aberta, ou com o socket sem servidor, recebe a instrução do que fazer.
"""

import tempfile
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from PyQt6.QtNetwork import QLocalSocket

from tools.driver import client, session
from tools.driver.protocol import (Command, DriverError, decode, failure,
                                   success)
from tools.driver.server import DriverServer


@pytest.fixture
def directory():
    """Pasta de sessão curta (o caminho do socket tem limite de tamanho no macOS)."""
    path = Path(tempfile.mkdtemp(prefix="s")) / "um"
    path.mkdir()
    yield path
    session.remove(path.parent)


class Handler:
    """Tratador que responde na hora ou, em `slow`, guarda a resposta para entregar depois."""

    def __init__(self) -> None:
        self.received: list[dict] = []
        self.pending: Callable[[dict], None] | None = None

    def __call__(self, message: dict, reply: Callable[[dict[str, Any]], None]) -> None:
        self.received.append(message)
        if message["command"] == "slow":
            self.pending = reply
        else:
            reply(success(echo=message["arguments"].get("texto")))


@pytest.fixture
def handler() -> Handler:
    return Handler()


@pytest.fixture
def server(directory: Path, handler: Handler, qtbot):
    idle = []
    server = DriverServer(session.server_name(directory), handler, lambda: idle.append(True), idle_seconds=60)
    server.idle_calls = idle
    server.start()
    session.write_meta(directory, session.SessionMeta(0, session.server_name(directory), 0.0))
    yield server
    server.stop()


def call_in_thread(qtbot, directory: Path, command: Command, **arguments) -> dict:
    """O cliente bloqueia à espera da resposta; numa thread, o loop do teste atende o servidor."""
    result: dict = {}

    def run() -> None:
        try:
            result["data"] = client.call(directory, command, 2, **arguments)
        except DriverError as error:
            result["error"] = str(error)

    thread = threading.Thread(target=run)
    thread.start()
    qtbot.waitUntil(lambda: not thread.is_alive(), timeout=4000)
    return result


def raw_line(qtbot, address: str, line: bytes) -> dict:
    socket = QLocalSocket()
    socket.connectToServer(address)
    assert socket.waitForConnected(1000)
    socket.write(line)
    qtbot.waitUntil(lambda: socket.waitForReadyRead(50) or socket.canReadLine(), timeout=2000)
    return decode(bytes(socket.readLine()).strip())


class TestServer:
    def test_request_gets_the_handler_answer(self, server: DriverServer, directory: Path, handler: Handler, qtbot):
        # When
        result = call_in_thread(qtbot, directory, Command.STATUS, texto="Açaí")

        # Then
        assert result == {"data": {"echo": "Açaí"}}
        assert handler.received == [{"command": "status", "arguments": {"texto": "Açaí"}}]

    def test_error_response_becomes_driver_error(self, directory: Path, qtbot):
        # Given
        server = DriverServer(
            session.server_name(directory), lambda message, reply: reply(failure("Não existe o id x.")), lambda: None
        )
        server.start()
        session.write_meta(directory, session.SessionMeta(0, session.server_name(directory), 0.0))

        # When
        result = call_in_thread(qtbot, directory, Command.CLICK, id="x")
        server.stop()

        # Then
        assert result == {"error": "Não existe o id x."}

    def test_invalid_line_gets_an_error_and_the_server_keeps_running(
        self, server: DriverServer, directory: Path, qtbot
    ):
        # When
        reply = raw_line(qtbot, session.server_name(directory), b"isto nao e json\n")
        result = call_in_thread(qtbot, directory, Command.STATUS, texto="ok")

        # Then
        assert not reply["ok"] and "Mensagem inválida" in reply["error"]
        assert result == {"data": {"echo": "ok"}}

    def test_second_request_is_refused_while_one_waits(
        self, server: DriverServer, directory: Path, handler: Handler, qtbot
    ):
        # Given
        address = session.server_name(directory)
        slow = QLocalSocket()
        slow.connectToServer(address)
        assert slow.waitForConnected(1000)
        slow.write(b'{"command": "slow", "arguments": {}}\n')
        qtbot.waitUntil(lambda: handler.pending is not None, timeout=2000)

        # When
        reply = raw_line(qtbot, address, b'{"command": "status", "arguments": {}}\n')
        handler.pending(success())

        # Then
        assert not reply["ok"] and "ainda está executando" in reply["error"]

    def test_idle_server_asks_to_quit_and_requests_postpone_it(self, directory: Path, handler: Handler, qtbot):
        # Given
        idle = []
        server = DriverServer(session.server_name(directory), handler, lambda: idle.append(True), idle_seconds=0.3)
        server.start()
        session.write_meta(directory, session.SessionMeta(0, session.server_name(directory), 0.0))

        # When
        for _ in range(3):
            qtbot.wait(150)
            call_in_thread(qtbot, directory, Command.STATUS)

        # Then
        assert idle == []
        qtbot.waitUntil(lambda: idle == [True], timeout=2000)
        server.stop()


class TestClient:
    def test_session_without_metadata_says_how_to_open(self, directory: Path):
        # When / Then
        with pytest.raises(DriverError, match="não está aberta.*tools.driver open"):
            client.call(directory, Command.STATUS, 1)

    def test_dead_socket_says_how_to_check(self, directory: Path):
        # Given
        session.write_meta(directory, session.SessionMeta(0, session.server_name(directory), 0.0))

        # When / Then
        with pytest.raises(DriverError, match="não responde.*status"):
            client.call(directory, Command.STATUS, 1)
