"""Cliente fino: fala com o app da sessão pelo socket local, uma linha JSON por pedido."""

from pathlib import Path
from typing import Any

from PyQt6.QtCore import QCoreApplication
from PyQt6.QtNetwork import QLocalSocket

from . import session
from .protocol import Command, DriverError, decode, encode, request

_CONNECT_MS = 2_000


def _application() -> QCoreApplication:
    return QCoreApplication.instance() or QCoreApplication([])


def call(directory: Path, command: Command, patience: float, **arguments: Any) -> dict[str, Any]:
    """Envia o comando e devolve o campo `data` da resposta. Resposta de erro levanta `DriverError`
    com a mensagem do app; sessão que não responde levanta `DriverError` dizendo como proceder."""
    _application()
    meta = session.read_meta(directory)
    if meta is None:
        raise DriverError(f"A sessão {directory.name!r} não está aberta. Abra com: python -m tools.driver open --session {directory.name}")
    socket = QLocalSocket()
    socket.connectToServer(meta.server)
    if not socket.waitForConnected(_CONNECT_MS):
        raise DriverError(
            f"A sessão {directory.name!r} não responde (app encerrado?). "
            f"Rode: python -m tools.driver status --session {directory.name}"
        )
    socket.write(encode(request(command, **arguments)))
    socket.flush()
    deadline_ms = int((patience + 5) * 1000)
    while not socket.canReadLine():
        if not socket.waitForReadyRead(deadline_ms):
            raise DriverError("O app não respondeu a tempo. Rode status para ver se a sessão ainda está viva.")
    response = decode(bytes(socket.readLine()).strip())
    socket.disconnectFromServer()
    if not response.get("ok"):
        raise DriverError(response.get("error", "Erro desconhecido do app."))
    return response.get("data", {})
