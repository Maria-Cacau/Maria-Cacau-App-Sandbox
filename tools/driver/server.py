"""Servidor local do driver, dentro do processo do app e no loop de eventos do Qt."""

from collections.abc import Callable
from typing import Any

from PyQt6.QtCore import QObject, QTimer
from PyQt6.QtNetwork import QLocalServer, QLocalSocket

from .protocol import DriverError, decode, encode, failure

IDLE_SECONDS = 30 * 60


class DriverServer(QObject):
    """Recebe um pedido JSON por linha e responde uma linha. Atende um pedido por vez: enquanto um
    espera o app assentar, outro recebe recusa imediata. Encerra o app sozinho depois de
    `idle_seconds` sem pedido."""

    def __init__(
        self,
        address: str,
        handler: Callable[[dict[str, Any], Callable[[dict[str, Any]], None]], None],
        on_idle: Callable[[], None],
        idle_seconds: float = IDLE_SECONDS,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._address = address
        self._handler = handler
        self._busy = False
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._server.newConnection.connect(self._on_connection)
        self._idle = QTimer(self)
        self._idle.setSingleShot(True)
        self._idle.setInterval(int(idle_seconds * 1000))
        self._idle.timeout.connect(on_idle)

    def start(self) -> None:
        QLocalServer.removeServer(self._address)
        if not self._server.listen(self._address):
            raise DriverError(f"Não consegui abrir o socket {self._address}: {self._server.errorString()}")
        self._idle.start()

    def stop(self) -> None:
        self._idle.stop()
        self._server.close()

    def _on_connection(self) -> None:
        while (socket := self._server.nextPendingConnection()) is not None:
            socket.readyRead.connect(lambda s=socket: self._on_ready(s))
            socket.disconnected.connect(socket.deleteLater)

    def _on_ready(self, socket: QLocalSocket) -> None:
        while socket.canReadLine():
            line = bytes(socket.readLine()).strip()
            self._idle.start()
            self._serve(socket, line)

    def _serve(self, socket: QLocalSocket, line: bytes) -> None:
        def send(message: dict[str, Any]) -> None:
            self._busy = False
            self._idle.start()
            socket.write(encode(message))
            socket.flush()

        if self._busy:
            socket.write(encode(failure("O app ainda está executando o comando anterior. Espere ele terminar (wait).")))
            return
        try:
            message = decode(line)
        except DriverError as error:
            socket.write(encode(failure(str(error))))
            return
        self._busy = True
        self._handler(message, send)
