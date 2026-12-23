"""Repositório do ViaCEP — único lugar que fala com a API de CEP."""

from typing import Any

import requests

from ..._runtime import Environment, runtime
from .errors import ZipLookupUnavailableError, ZipNotFoundError

_VIACEP_URL = "https://viacep.com.br/ws/{}/json/"
_TIMEOUT = (5, 5)


def _get(url: str, timeout: tuple[float, float]) -> requests.Response:
    if runtime.environment is Environment.TEST:
        from ...testing import fake_viacep_get

        return fake_viacep_get(url, timeout=timeout)
    return requests.get(url, timeout=timeout)


class ViaCepRepository:
    def fetch(self, zip_code: str) -> dict[str, Any]:
        try:
            response = _get(_VIACEP_URL.format(zip_code), _TIMEOUT)
            if response.status_code != 200:
                raise ZipLookupUnavailableError(f"[{response.status_code}]")
            body = response.json()
        except (requests.exceptions.RequestException, ValueError) as exc:
            raise ZipLookupUnavailableError(str(exc)) from exc

        if not isinstance(body, dict):
            raise ZipLookupUnavailableError("body is not a JSON object")
        if "erro" in body:
            raise ZipNotFoundError()
        if not body.get("localidade") or not body.get("uf"):
            raise ZipLookupUnavailableError("missing city or state")
        return body
