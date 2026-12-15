"""Protocolo entre o cliente e o app: uma mensagem JSON por linha, pedido e resposta."""

import json
from enum import StrEnum
from typing import Any


class Command(StrEnum):
    STATUS = "status"
    TREE = "tree"
    CLICK = "click"
    SET = "set"
    PRESS = "press"
    READ = "read"
    SHOT = "shot"
    WAIT = "wait"
    REQUESTS = "requests"
    REQUEST = "request"
    RESPOND = "respond"
    CALL = "call"
    RECORD = "record"
    ANSWER_FILE = "answer_file"
    CLIPBOARD = "clipboard"
    QUIT = "quit"


class DriverError(Exception):
    """Falha esperada de um comando; a mensagem é uma linha que diz o que fazer em seguida."""


def encode(message: dict[str, Any]) -> bytes:
    return json.dumps(message, ensure_ascii=False).encode() + b"\n"


def decode(line: bytes) -> dict[str, Any]:
    """Levanta `DriverError` quando a linha não é um objeto JSON."""
    try:
        message = json.loads(line)
    except ValueError:
        raise DriverError("Mensagem inválida: não é JSON.") from None
    if not isinstance(message, dict):
        raise DriverError("Mensagem inválida: esperado um objeto JSON.")
    return message


def request(command: Command, **arguments: Any) -> dict[str, Any]:
    return {"command": command.value, "arguments": arguments}


def success(**data: Any) -> dict[str, Any]:
    return {"ok": True, "data": data}


def failure(error: str) -> dict[str, Any]:
    return {"ok": False, "error": error}
