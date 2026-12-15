"""Backend e arquivos de certificado dos testes de Configurações."""

import json
from pathlib import Path

from maria_cacau.core.environment import DATA_DIR
from maria_cacau.core.network import (HTTPMethod, HTTPRequest, HTTPResponse,
                                      override)
from maria_cacau.core.storage import CacheStorage, SecurityStorage, StorageKey

ACCOUNT = "service@example-project.iam.example.com"
SHEET_URL = "https://docs.google.com/spreadsheets/d/{}/edit#gid=0"


class BackendSpy:
    """Spy do backend local: guarda cada request e devolve a resposta programada (200 sem corpo por
    padrão) ou levanta o erro programado."""

    def __init__(self) -> None:
        self.requests: list[HTTPRequest] = []
        self._status = 200
        self._body = b"{}"
        self._error: Exception | None = None

    def answer(self, status: int, body: dict | bytes = b"{}") -> None:
        self._status = status
        self._body = body if isinstance(body, bytes) else json.dumps(body).encode()

    def fail(self, error: Exception) -> None:
        self._error = error

    def execute(self, request: HTTPRequest) -> HTTPResponse:
        self.requests.append(request)
        if self._error is not None:
            raise self._error
        return HTTPResponse(self._status, {}, self._body)

    def calls(self) -> list[tuple[HTTPMethod, str]]:
        return [(request.method, request.path) for request in self.requests]


def install_backend() -> BackendSpy:
    spy = BackendSpy()
    override(spy)
    return spy


def write_json(directory: Path, name: str, content: object) -> str:
    path = directory / name
    path.write_text(json.dumps(content), encoding="utf-8")
    return str(path)


def write_bytes(directory: Path, name: str, content: bytes) -> str:
    path = directory / name
    path.write_bytes(content)
    return str(path)


def service_account(**extra: object) -> dict:
    return {"type": "service_account", "client_email": ACCOUNT, "private_key": "fake-key", **extra}


def seed_certificate() -> dict:
    """Certificado já configurado, sem passar pelo backend; devolve o objeto guardado."""
    credentials = service_account()
    SecurityStorage().save(json.dumps(credentials), StorageKey.GOOGLE_CREDENTIALS)
    return credentials


def seed_sheets(sheets: list[tuple[str, str]], active: str | None = None) -> None:
    """Planilhas salvas como (nome, id); `active` None não grava qual está em uso (versão antiga)."""
    cache = CacheStorage(DATA_DIR)
    cache.save([{"nome": name, "sheet_id": sheet_id} for name, sheet_id in sheets], StorageKey.SHEETS)
    if active is not None:
        cache.save(active, StorageKey.ACTIVE_SHEET)
