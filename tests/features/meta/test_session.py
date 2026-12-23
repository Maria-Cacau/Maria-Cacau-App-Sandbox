"""`MetaSession`: guarda em memória as credenciais da Conversions API que o app enviou.

Cenários:
- sessão nova começa vazia;
- `set` guarda as credenciais e `current` devolve exatamente elas; um segundo `set` troca as primeiras;
- `clear` esvazia, inclusive quando já estava vazia;
- credencial é imutável e o código de teste é opcional.

Fora deste arquivo: a validação do que chega pela rota (`test_service.py`) e o uso no envio
(`test_connection_flow.py`).
"""

import dataclasses

import pytest

from maria_cacau_backend.features.meta.session import MetaCredentials, MetaSession


class TestMetaSession:
    def test_new_session_is_empty(self) -> None:
        """Nada foi enviado ainda: não há credencial."""
        # Given / When
        session = MetaSession()

        # Then
        assert session.current() is None

    def test_set_keeps_the_credentials(self) -> None:
        """A sessão devolve a mesma credencial que recebeu."""
        # Given
        session = MetaSession()
        credentials = MetaCredentials("token-17", "9876543210", "TEST42")

        # When
        session.set(credentials)

        # Then
        assert session.current() == MetaCredentials("token-17", "9876543210", "TEST42")

    def test_set_replaces_the_previous_credentials(self) -> None:
        """A credencial nova substitui a anterior por inteiro."""
        # Given
        session = MetaSession()
        session.set(MetaCredentials("token-1", "111", "TEST1"))

        # When
        session.set(MetaCredentials("token-2", "222"))

        # Then
        assert session.current() == MetaCredentials("token-2", "222", None)

    def test_clear_empties_the_session(self) -> None:
        """Depois de limpar, não sobra credencial."""
        # Given
        session = MetaSession()
        session.set(MetaCredentials("token-1", "111"))

        # When
        session.clear()

        # Then
        assert session.current() is None

    def test_clear_on_empty_session_is_harmless(self) -> None:
        """Limpar uma sessão vazia não levanta erro."""
        # Given
        session = MetaSession()

        # When
        session.clear()

        # Then
        assert session.current() is None

    def test_test_event_code_is_optional(self) -> None:
        """Sem código de teste o envio é de produção."""
        # Given / When
        credentials = MetaCredentials("token-1", "111")

        # Then
        assert credentials.test_event_code is None

    def test_credentials_are_immutable(self) -> None:
        """Credencial guardada não muda por fora da sessão."""
        # Given
        credentials = MetaCredentials("token-1", "111")

        # When / Then
        with pytest.raises(dataclasses.FrozenInstanceError):
            credentials.access_token = "outro"  # type: ignore[misc]
