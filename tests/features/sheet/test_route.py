"""Rotas de planilha: `PUT /sheet/<id>` e `DELETE /sheet`.

Cenários:
- `PUT` entrega o id do caminho ao serviço, para ids diferentes, e responde 204 sem corpo;
- `DELETE` chama a remoção e responde 204;
- falha do serviço responde o status do erro.

Fora deste arquivo: o que o serviço faz com o id e o texto dos erros.
"""

import pytest

from maria_cacau_backend import Environment, HTTPMethod, HTTPRequest
from maria_cacau_backend._server import BackendServer
from maria_cacau_backend.data_source.errors._errors import (
    SheetAccessDeniedError,
    SheetNotFoundError,
)
from maria_cacau_backend.features.sheet import route
from tests.mocks.network import CallSpy


class TestSheetRoute:
    @pytest.mark.parametrize("sheet_id", ["1AbC", "outro-id_2"])
    def test_select_passes_path_id(self, monkeypatch, sheet_id: str) -> None:
        """O id do caminho chega ao serviço e a resposta é 204 sem corpo."""
        # Given
        spy = CallSpy()
        monkeypatch.setattr(route, "_service", spy)

        # When
        response = BackendServer(Environment.TEST).execute(
            HTTPRequest(path=f"/sheet/{sheet_id}", method=HTTPMethod.PUT)
        )

        # Then
        assert spy.calls == [("select", (sheet_id,))]
        assert (response.status_code, response.body) == (204, b"")

    def test_remove_answers_204(self, monkeypatch) -> None:
        """Remover a planilha chama o serviço e responde 204."""
        # Given
        spy = CallSpy()
        monkeypatch.setattr(route, "_service", spy)

        # When
        response = BackendServer(Environment.TEST).execute(
            HTTPRequest(path="/sheet", method=HTTPMethod.DELETE)
        )

        # Then
        assert spy.calls == [("remove", ())]
        assert response.status_code == 204

    @pytest.mark.parametrize(
        ("error", "status"),
        [(SheetNotFoundError(), 404), (SheetAccessDeniedError(), 403)],
    )
    def test_select_failure_answers_error_status(
        self, monkeypatch, error: Exception, status: int
    ) -> None:
        """Planilha inexistente e sem permissão respondem cada uma o seu status."""
        # Given
        monkeypatch.setattr(route, "_service", CallSpy(error=error))

        # When
        response = BackendServer(Environment.TEST).execute(
            HTTPRequest(path="/sheet/x", method=HTTPMethod.PUT)
        )

        # Then
        assert response.status_code == status
