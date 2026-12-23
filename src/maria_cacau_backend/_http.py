import json
from dataclasses import dataclass, field
from enum import StrEnum


class HTTPMethod(StrEnum):
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    DELETE = "DELETE"


@dataclass
class HTTPRequest:
    path: str  # só o /caminho, sem base_url
    method: HTTPMethod = HTTPMethod.GET
    headers: dict[str, str] = field(default_factory=dict)
    params: dict[str, str] | None = None  # query params: ?a=1&b=2
    body: dict | None = None  # payload JSON


@dataclass
class HTTPResponse:
    status_code: int
    headers: dict[str, str]
    body: bytes

    def json(self) -> dict:
        r"""Decodifica o body para um objeto."""
        return json.loads(self.body)

    @property
    def is_success(self) -> bool:
        r"""Indica se a resposta foi bem sucedida (status code 2xx)."""
        return 200 <= self.status_code < 300
