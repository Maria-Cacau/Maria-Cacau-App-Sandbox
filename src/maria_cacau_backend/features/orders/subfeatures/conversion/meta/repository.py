"""Repositório da Meta — único lugar que fala com a Conversions API.

A credencial vem da sessão em memória do backend (`PUT /meta`). É lida a cada chamada, então trocar
a credencial já vale no próximo envio.
"""

import json

import requests

from ......_runtime import Environment, runtime
from .....meta import meta_session
from .....meta.session import MetaCredentials
from ..errors import (
    MetaAuthError,
    MetaNotConfiguredError,
    MetaRejectedError,
    MetaUnavailableError,
)

_VERSION = "v26.0"
_GRAPH_URL = f"https://graph.facebook.com/{_VERSION}"

# Códigos de erro da Graph API. Limite de requisição também chega com tipo OAuthException, então a
# classificação é pelo código, não pelo tipo.
_RATE_LIMIT_CODES = frozenset({4, 17, 32, 613})
_AUTH_CODES = frozenset({102, 190, 10})


def _post(url: str, data: dict, timeout: float) -> requests.Response:
    if runtime.environment is Environment.TEST:
        from ......testing import fake_meta_post

        return fake_meta_post(url, data=data, timeout=timeout)
    return requests.post(url, data=data, timeout=timeout)


class MetaRepository:
    def ensure_configured(self) -> None:
        self._credentials()

    def is_test_mode(self) -> bool:
        return bool(self._credentials().test_event_code)

    def send_event(self, event: dict, *, timeout: float = 30.0) -> dict:
        """Com `test_event_code`, o evento cai na área de teste, sem afetar otimização, atribuição
        ou relatório."""
        credentials = self._credentials()
        data = {"access_token": credentials.access_token, "data": json.dumps([event])}
        if credentials.test_event_code:
            data["test_event_code"] = credentials.test_event_code

        try:
            response = _post(
                f"{_GRAPH_URL}/{credentials.dataset_id}/events", data, timeout
            )
            body = response.json()
        except (requests.exceptions.RequestException, ValueError) as exc:
            raise MetaUnavailableError(str(exc)) from exc

        if response.ok:
            return body

        error = body.get("error", {}) if isinstance(body, dict) else {}
        code = error.get("code")
        detail = f"[{response.status_code}] {error.get('message', '')} (fbtrace_id={error.get('fbtrace_id', '')})"

        # Indisponibilidade não é recusa: marcar `Negado` travaria na tela um pedido que só pegou
        # instabilidade da Meta.
        if (
            response.status_code == 429
            or response.status_code >= 500
            or code in _RATE_LIMIT_CODES
        ):
            raise MetaUnavailableError(detail)
        if code in _AUTH_CODES or (isinstance(code, int) and 200 <= code < 300):
            raise MetaAuthError(detail)
        raise MetaRejectedError(detail)

    def _credentials(self) -> MetaCredentials:
        credentials = meta_session.current()
        if credentials is None:
            raise MetaNotConfiguredError()
        return credentials
