"""Rede do modo real: só chega ao Google, e só para ler.

`gspread` e a renovação do token do `google-auth` passam por `requests.Session`, e toda chamada do `requests`
(inclusive cada redirecionamento) termina em `HTTPAdapter.send`; é lá que a conferência fica."""

import requests
from requests.adapters import HTTPAdapter
from urllib3.util import parse_url

from .patching import Patches

_SUFFIX = ".googleapis.com"
_HOSTS = frozenset({"googleapis.com", "accounts.google.com", "oauth2.google.com"})
_TOKEN_HOSTS = frozenset({"oauth2.googleapis.com", "accounts.google.com", "oauth2.google.com"})
_READ_METHODS = frozenset({"GET", "HEAD"})


class NetworkRefusedError(requests.exceptions.ConnectionError):
    """Chamada recusada pelo modo de dados reais; para quem chama, é uma falha de conexão."""


def check(method: str | None, url: str | None) -> None:
    """Recusa o que não for HTTPS para o Google, e escrita (qualquer método além de GET e HEAD) fora da
    obtenção do token."""
    target = parse_url(url or "")
    host = (target.host or "").lower().rstrip(".")
    if target.scheme != "https" or not (host in _HOSTS or host.endswith(_SUFFIX)):
        raise NetworkRefusedError(f"Modo de dados reais: só o Google é acessível, e {url!r} foi recusado.")
    if (method or "GET").upper() not in _READ_METHODS and host not in _TOKEN_HOSTS:
        raise NetworkRefusedError(f"Modo de dados reais: só leitura; {method} para {host} foi recusado.")


def install(patches: Patches) -> None:
    original = HTTPAdapter.send

    def send(self, request, *args, **kwargs):
        check(request.method, request.url)
        return original(self, request, *args, **kwargs)

    patches.set(HTTPAdapter, "send", send)
