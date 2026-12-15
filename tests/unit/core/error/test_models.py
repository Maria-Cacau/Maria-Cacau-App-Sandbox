"""`ErrorModel`: o erro que a tela recebe, com código, mensagem do usuário e mensagem técnica.

Cenários:
- a mensagem da exceção é a mensagem do usuário;
- `from_error` copia os três campos de qualquer objeto com eles;
- `to_popup` monta o diálogo com o código no título, a mensagem do usuário e o detalhe técnico.

Fora deste arquivo: quem cria o `ErrorModel` (`test_errors.py`, `test_error_mapper.py`).
"""

from types import SimpleNamespace

import pytest

from maria_cacau.core.error import ErrorModel


class TestErrorModel:
    def test_exception_message_is_user_message(self) -> None:
        """`str(erro)` mostra o texto do usuário, não o técnico."""
        # Given / When
        error = ErrorModel(code="DS10", user_message="Planilha não encontrada.", dev_message="Spreadsheet not found.")

        # Then
        assert str(error) == "Planilha não encontrada."
        assert isinstance(error, Exception)

    @pytest.mark.parametrize(
        ("code", "user", "dev"),
        [("DS10", "Planilha não encontrada.", "Spreadsheet not found."), ("X1", "Outra", "Other")],
    )
    def test_from_error_copies_the_three_fields(self, code: str, user: str, dev: str) -> None:
        """Os três campos vêm do objeto de origem, sem trocar um pelo outro."""
        # Given
        source = SimpleNamespace(code=code, user_message=user, dev_message=dev)

        # When
        error = ErrorModel.from_error(source)

        # Then
        assert (error.code, error.user_message, error.dev_message) == (code, user, dev)

    def test_to_popup_has_code_title_message_and_detail(self) -> None:
        """O diálogo mostra o código no título, a mensagem do usuário e o detalhe técnico."""
        # Given
        error = ErrorModel(code="DS14", user_message="Limite atingido.", dev_message="Quota exceeded.")

        # When
        popup = error.to_popup()

        # Then
        assert (popup.title, popup.message, popup.detail) == ("Erro DS14", "Limite atingido.", "Quota exceeded.")
