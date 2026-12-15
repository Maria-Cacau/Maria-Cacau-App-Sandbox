"""Erros da camada de rede: hierarquia e dados que carregam.

Cenários:
- todos herdam de `NetworkError`;
- `HTTPRequestError` guarda a causa (ou nenhuma); `HTTPResponseError` guarda status e resposta.

Fora deste arquivo: quando cada erro é levantado (`test_api.py`, `test_config.py`).
"""

from maria_cacau.core.network import (HTTPRequestError, HTTPResponse,
                                      HTTPResponseError, NetworkError)
from maria_cacau.core.network._errors import NetworkNotConfiguredError


class TestNetworkErrors:
    def test_all_errors_are_network_errors(self) -> None:
        """Quem captura `NetworkError` pega qualquer falha da camada."""
        # Given
        response = HTTPResponse(500, {}, b"")

        # When
        errors = [NetworkNotConfiguredError(), HTTPRequestError("x"), HTTPResponseError(500, response)]

        # Then
        assert all(isinstance(error, NetworkError) for error in errors)

    def test_request_error_keeps_message_and_cause(self) -> None:
        """A causa original fica acessível para quem precisar dela."""
        # Given
        cause = ConnectionError("sem rede")

        # When
        error = HTTPRequestError("falhou", cause)

        # Then
        assert (str(error), error.cause) == ("falhou", cause)

    def test_request_error_without_cause(self) -> None:
        """Sem causa informada, o atributo é vazio."""
        # Given / When / Then
        assert HTTPRequestError("falhou").cause is None
