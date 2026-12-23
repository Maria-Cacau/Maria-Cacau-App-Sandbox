"""Rotas `PUT /meta` e `DELETE /meta`: conectam e desconectam a Meta pelo servidor do back.

Cenários:
- `PUT /meta` válido: 204 sem corpo e a credencial fica na sessão, com e sem `test_event_code`;
- corpo inválido: 422 `DS04` com os textos fixos e a credencial anterior intacta (token em branco ou
  ausente, `dataset_id` em branco ou ausente, `settings` que não é objeto ou ausente, corpo vazio ou que não é objeto,
  `test_event_code` de tipo errado);
- `DELETE /meta`: 204 sem corpo e a sessão fica vazia, com ou sem credencial antes;
- as rotas não dependem da planilha: respondem sem fonte de dados conectada.

Fora deste arquivo: a regra de cada campo em detalhe (`test_service.py`) e o efeito no envio de
conversão (`test_connection_flow.py`).
"""

import pytest

from maria_cacau_backend import Environment, HTTPMethod, HTTPRequest, HTTPResponse
from maria_cacau_backend._server import BackendServer
from maria_cacau_backend.features.meta import meta_session
from maria_cacau_backend.features.meta.session import MetaCredentials

PREVIOUS = MetaCredentials("token-antigo", "111", "TEST1")


def put_meta(body: dict | list | str | None) -> HTTPResponse:
    return BackendServer(Environment.TEST).execute(
        HTTPRequest(path="/meta", method=HTTPMethod.PUT, body=body)
    )


def delete_meta() -> HTTPResponse:
    return BackendServer(Environment.TEST).execute(
        HTTPRequest(path="/meta", method=HTTPMethod.DELETE)
    )


class TestMetaRoutePut:
    @pytest.mark.parametrize(
        ("body", "expected"),
        [
            (
                {"access_token": "token-17", "settings": {"dataset_id": "9876543210"}},
                MetaCredentials("token-17", "9876543210", None),
            ),
            (
                {
                    "access_token": "token-23",
                    "settings": {"dataset_id": "55", "test_event_code": "TEST42"},
                },
                MetaCredentials("token-23", "55", "TEST42"),
            ),
        ],
    )
    def test_valid_body_answers_204_and_keeps_credentials(
        self, body: dict, expected: MetaCredentials
    ) -> None:
        """Corpo válido: 204 sem corpo e a sessão guarda o que veio."""
        # When
        response = put_meta(body)

        # Then
        assert (response.status_code, response.body) == (204, b"")
        assert meta_session.current() == expected

    @pytest.mark.parametrize(
        "body",
        [
            {"access_token": "", "settings": {"dataset_id": "222"}},
            {"access_token": "   ", "settings": {"dataset_id": "222"}},
            {"settings": {"dataset_id": "222"}},
            {"access_token": "token-novo", "settings": {"dataset_id": ""}},
            {"access_token": "token-novo", "settings": {"dataset_id": "  "}},
            {"access_token": "token-novo", "settings": {}},
            {"access_token": "token-novo", "settings": "222"},
            {"access_token": "token-novo", "settings": ["222"]},
            {"access_token": "token-novo"},
            {
                "access_token": "token-novo",
                "settings": {"dataset_id": "222", "test_event_code": 123},
            },
            {
                "access_token": "token-novo",
                "settings": {"dataset_id": "222", "test_event_code": ["T"]},
            },
            {},
            None,
            ["token-novo"],
            "token-novo",
        ],
    )
    def test_invalid_body_answers_422_and_keeps_previous_credentials(
        self, body: dict | list | str | None
    ) -> None:
        """Corpo inválido: 422 `DS04` e a credencial que já estava na sessão continua."""
        # Given
        meta_session.set(PREVIOUS)

        # When
        response = put_meta(body)

        # Then
        assert response.status_code == 422
        assert response.json() == {
            "code": "DS04",
            "user_message": "Formato das credenciais inválido.",
            "dev_message": "Credentials file is missing required fields.",
        }
        assert meta_session.current() == PREVIOUS

    def test_put_again_replaces_the_credentials(self) -> None:
        """Um segundo PUT válido troca a credencial."""
        # Given
        put_meta({"access_token": "token-1", "settings": {"dataset_id": "111"}})

        # When
        response = put_meta(
            {"access_token": "token-2", "settings": {"dataset_id": "222"}}
        )

        # Then
        assert response.status_code == 204
        assert meta_session.current() == MetaCredentials("token-2", "222", None)


class TestMetaRouteDelete:
    def test_delete_answers_204_and_clears_the_session(self) -> None:
        """DELETE tira a credencial da sessão."""
        # Given
        meta_session.set(PREVIOUS)

        # When
        response = delete_meta()

        # Then
        assert (response.status_code, response.body) == (204, b"")
        assert meta_session.current() is None

    def test_delete_without_credentials_answers_204(self) -> None:
        """Desconectar sem ter conectado também é 204."""
        # When
        response = delete_meta()

        # Then
        assert (response.status_code, response.body) == (204, b"")
        assert meta_session.current() is None
