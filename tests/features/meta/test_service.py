"""`MetaService`: valida o que o app envia da Meta e guarda ou apaga a credencial da sessão.

Cenários:
- `connect` válido guarda token, dataset e código de teste; código vazio ou ausente vira `None`;
- token em branco (vazio, só espaços, ausente, não texto) recusado com `CredentialsFormatError` (DS04);
- `dataset_id` em branco (vazio, só espaços, ausente, não texto) recusado;
- `settings` que não é objeto (ausente, texto, lista, número) recusado;
- `test_event_code` que não é texto (número, lista) recusado;
- recusa nunca mexe na credencial que já estava na sessão;
- `connect` de novo troca a credencial; `disconnect` apaga, com ou sem credencial.

Fora deste arquivo: status HTTP e corpo da resposta (`test_route.py`) e o uso da credencial no envio
(`test_connection_flow.py`).
"""

import pytest

from maria_cacau_backend.data_source.errors._errors import CredentialsFormatError
from maria_cacau_backend.features.meta import meta_session
from maria_cacau_backend.features.meta.service import MetaService
from maria_cacau_backend.features.meta.session import MetaCredentials

PREVIOUS = MetaCredentials("token-antigo", "111", "TEST1")


class TestMetaServiceConnect:
    @pytest.mark.parametrize(
        ("token", "settings", "expected"),
        [
            (
                "token-17",
                {"dataset_id": "9876543210"},
                MetaCredentials("token-17", "9876543210", None),
            ),
            (
                "token-23",
                {"dataset_id": "55", "test_event_code": "TEST42"},
                MetaCredentials("token-23", "55", "TEST42"),
            ),
            (
                "token-8",
                {"dataset_id": "77", "test_event_code": ""},
                MetaCredentials("token-8", "77", None),
            ),
            (
                "token-9",
                {"dataset_id": "78", "test_event_code": None},
                MetaCredentials("token-9", "78", None),
            ),
        ],
    )
    def test_valid_credentials_are_kept(
        self, token: str, settings: dict, expected: MetaCredentials
    ) -> None:
        """Token e dataset preenchidos entram na sessão; código de teste vazio vira `None`."""
        # Given
        service = MetaService()

        # When
        service.connect(token, settings)

        # Then
        assert meta_session.current() == expected

    @pytest.mark.parametrize("token", ["", "   ", None, 123, ["token"]])
    def test_blank_token_is_refused(self, token: object) -> None:
        """Sem token de verdade a conexão é recusada."""
        # Given
        meta_session.set(PREVIOUS)

        # When / Then
        with pytest.raises(CredentialsFormatError):
            MetaService().connect(token, {"dataset_id": "222"})
        assert meta_session.current() == PREVIOUS

    @pytest.mark.parametrize("dataset_id", ["", "   ", None, 222, ["222"]])
    def test_blank_dataset_is_refused(self, dataset_id: object) -> None:
        """Sem dataset de verdade a conexão é recusada."""
        # Given
        meta_session.set(PREVIOUS)

        # When / Then
        with pytest.raises(CredentialsFormatError):
            MetaService().connect("token-novo", {"dataset_id": dataset_id})
        assert meta_session.current() == PREVIOUS

    def test_missing_dataset_key_is_refused(self) -> None:
        """`settings` sem a chave `dataset_id` também é recusado."""
        # Given
        meta_session.set(PREVIOUS)

        # When / Then
        with pytest.raises(CredentialsFormatError):
            MetaService().connect("token-novo", {"test_event_code": "TEST9"})
        assert meta_session.current() == PREVIOUS

    @pytest.mark.parametrize("settings", [None, "dataset", ["dataset_id"], 5])
    def test_settings_that_are_not_an_object_are_refused(
        self, settings: object
    ) -> None:
        """`settings` precisa ser um objeto."""
        # Given
        meta_session.set(PREVIOUS)

        # When / Then
        with pytest.raises(CredentialsFormatError):
            MetaService().connect("token-novo", settings)
        assert meta_session.current() == PREVIOUS

    @pytest.mark.parametrize("code", [123, ["TEST1"], True])
    def test_test_event_code_that_is_not_text_is_refused(self, code: object) -> None:
        """Código de teste, quando vem, é texto."""
        # Given
        meta_session.set(PREVIOUS)

        # When / Then
        with pytest.raises(CredentialsFormatError):
            MetaService().connect(
                "token-novo", {"dataset_id": "222", "test_event_code": code}
            )
        assert meta_session.current() == PREVIOUS

    def test_connect_again_replaces_the_credentials(self) -> None:
        """A segunda conexão vale no lugar da primeira."""
        # Given
        service = MetaService()
        service.connect("token-1", {"dataset_id": "111", "test_event_code": "TEST1"})

        # When
        service.connect("token-2", {"dataset_id": "222"})

        # Then
        assert meta_session.current() == MetaCredentials("token-2", "222", None)


class TestMetaServiceDisconnect:
    def test_disconnect_clears_the_session(self) -> None:
        """Depois de desconectar não sobra credencial."""
        # Given
        meta_session.set(PREVIOUS)

        # When
        MetaService().disconnect()

        # Then
        assert meta_session.current() is None

    def test_disconnect_without_credentials_is_harmless(self) -> None:
        """Desconectar sem ter conectado não levanta erro."""
        # Given / When
        MetaService().disconnect()

        # Then
        assert meta_session.current() is None
