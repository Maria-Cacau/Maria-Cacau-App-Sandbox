"""Escolha do client de rede: `configure`, `override`, `clear_override` e `get_client`.

Cenários:
- sem client configurado: `NetworkNotConfiguredError` com a mensagem de orientação;
- client configurado é o usado; reconfigurar troca;
- override vence o client configurado; limpar o override volta ao configurado;
- override sem client configurado funciona; limpar sem configurado volta ao erro.

Fora deste arquivo: a chamada em si (`test_api.py`) e o isolamento entre testes (`test_isolation.py`).
"""

import pytest

from maria_cacau.core.network import (_config, clear_override, configure,
                                      override)
from maria_cacau.core.network._errors import NetworkNotConfiguredError
from tests.mocks.network import RecordingClient


@pytest.fixture(autouse=True)
def clean_config(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_config, "_active_client", None)
    monkeypatch.setattr(_config, "_override_client", None)


class TestConfig:
    def test_unconfigured_raises_with_guidance(self) -> None:
        """Usar a rede antes de `configure` falha dizendo o que fazer."""
        # Given / When / Then
        with pytest.raises(NetworkNotConfiguredError, match="Chame configure"):
            _config.get_client()

    def test_configured_client_is_returned(self) -> None:
        """O client configurado é o que a chamada usa."""
        # Given
        client = RecordingClient()

        # When
        configure(client)

        # Then
        assert _config.get_client() is client

    def test_configure_again_replaces_client(self) -> None:
        """A segunda configuração substitui a primeira."""
        # Given
        first, second = RecordingClient(), RecordingClient()
        configure(first)

        # When
        configure(second)

        # Then
        assert _config.get_client() is second

    def test_override_wins_over_configured(self) -> None:
        """O override tem prioridade sobre o client configurado."""
        # Given
        configured, overriding = RecordingClient(), RecordingClient()
        configure(configured)

        # When
        override(overriding)

        # Then
        assert _config.get_client() is overriding

    def test_clear_override_returns_to_configured(self) -> None:
        """Sem o override, volta o client configurado."""
        # Given
        configured = RecordingClient()
        configure(configured)
        override(RecordingClient())

        # When
        clear_override()

        # Then
        assert _config.get_client() is configured

    def test_override_works_without_configured_client(self) -> None:
        """Override sozinho basta: não exige `configure`."""
        # Given
        overriding = RecordingClient()

        # When
        override(overriding)

        # Then
        assert _config.get_client() is overriding

    def test_clear_override_without_configured_raises_again(self) -> None:
        """Sem override nem client configurado, volta o erro de rede não configurada."""
        # Given
        override(RecordingClient())

        # When
        clear_override()

        # Then
        with pytest.raises(NetworkNotConfiguredError):
            _config.get_client()
