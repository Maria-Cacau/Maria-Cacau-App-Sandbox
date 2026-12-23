"""Erros do envio de conversão (`CV01`-`CV05` e `MT01`-`MT04`): código, status e texto ao usuário.

Cenários:
- cada erro leva o código, o status HTTP e o texto ao usuário literais (o app mostra o texto e decide pelo
  código);
- o detalhe, quando vem, é acrescentado ao texto técnico e nunca ao texto do usuário; sem detalhe o texto
  técnico fica como está;
- todos são `BackendError`, que o servidor sabe responder.

Fora deste arquivo: quando cada erro é levantado (`test_validation.py`, `test_service.py` e
`meta/test_repository.py`).
"""

import pytest

from maria_cacau_backend.errors import BackendError
from maria_cacau_backend.features.orders.subfeatures.conversion import errors

CASES = [
    (errors.OrderIgnoredError, "CV01", 422, "Pedido marcado para não enviar."),
    (
        errors.NoContactError,
        "CV02",
        422,
        "Pedido sem telefone e sem e-mail — não é possível enviar.",
    ),
    (
        errors.NoPaymentDateError,
        "CV03",
        422,
        "Pedido sem data de 1º pagamento válida — não é possível calcular a data do evento.",
    ),
    (
        errors.OutsideWindowError,
        "CV04",
        422,
        "Fora do prazo da Meta — mais de 7 dias desde o pagamento.",
    ),
    (
        errors.ZeroTotalError,
        "CV05",
        422,
        "Valor total zerado — pedido provavelmente cancelado.",
    ),
    (
        errors.MetaNotConfiguredError,
        "MT01",
        503,
        "Credenciais da Meta não configuradas.",
    ),
    (
        errors.MetaUnavailableError,
        "MT02",
        502,
        "Não foi possível falar com a Meta. Tente novamente em instantes.",
    ),
    (errors.MetaAuthError, "MT03", 401, "Credenciais da Meta inválidas ou expiradas."),
    (errors.MetaRejectedError, "MT04", 502, "A Meta recusou o envio deste pedido."),
]


class TestConversionErrors:
    @pytest.mark.parametrize(
        ("error_type", "code", "status", "user_message"),
        CASES,
        ids=[c[1] for c in CASES],
    )
    def test_code_status_and_user_message(
        self, error_type: type[BackendError], code: str, status: int, user_message: str
    ) -> None:
        """Cada erro responde o código, o status e o texto combinados com o app."""
        # Given / When
        error = error_type()

        # Then
        assert (error.code, error.http_status, error.user_message) == (
            code,
            status,
            user_message,
        )
        assert isinstance(error, BackendError)

    def test_detail_is_appended_to_the_technical_message_only(self) -> None:
        """O `fbtrace_id` e afins vão para o texto técnico; o usuário não os vê."""
        # Given / When
        error = errors.MetaRejectedError("[400] invalid (fbtrace_id=ABC)")

        # Then
        assert (
            error.dev_message
            == "Graph API rejected the event: [400] invalid (fbtrace_id=ABC)"
        )
        assert error.user_message == "A Meta recusou o envio deste pedido."

    def test_without_detail_the_technical_message_is_unchanged(self) -> None:
        """Sem detalhe não sobra espaço nem texto a mais."""
        # Given / When
        error = errors.OrderIgnoredError()

        # Then
        assert error.dev_message == "Meta Status is Ignorado."
