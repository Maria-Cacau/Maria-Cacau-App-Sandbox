"""Fábricas de erro de `core/error/errors.py`: `unexpected_error` e `http_error`.

Cenários:
- `unexpected_error`: código E001, mensagem genérica sem o texto da exceção, detalhe com tipo e texto;
- `http_error`: código `HTTP<status>` e detalhe com o status, para qualquer status.

Fora deste arquivo: os textos fixos dos códigos A/C/E (conteúdo de tela) e a conversão do corpo do
backend (`test_error_mapper.py`).
"""

import pytest

from maria_cacau.core.error import http_error, unexpected_error


class TestUnexpectedError:
    @pytest.mark.parametrize(
        ("cause", "dev"),
        [(ValueError("valor ruim"), "ValueError: valor ruim"), (KeyError("k"), "KeyError: 'k'")],
    )
    def test_generic_message_and_technical_detail(self, cause: Exception, dev: str) -> None:
        """O usuário vê um texto genérico; só o detalhe técnico leva o tipo e a causa."""
        # Given / When
        error = unexpected_error(cause)

        # Then
        assert error.code == "E001"
        assert error.user_message == "Um erro inesperado aconteceu. Contate o suporte técnico."
        assert error.dev_message == dev


class TestHttpError:
    @pytest.mark.parametrize("status", [404, 500, 502])
    def test_code_and_detail_follow_status(self, status: int) -> None:
        """Código e detalhe levam o status recebido; o texto do usuário é o mesmo."""
        # Given / When
        error = http_error(status)

        # Then
        assert error.code == f"HTTP{status}"
        assert error.dev_message == f"HTTP {status} — body não é JSON"
        assert error.user_message == "Erro ao buscar os dados. Tente novamente."
