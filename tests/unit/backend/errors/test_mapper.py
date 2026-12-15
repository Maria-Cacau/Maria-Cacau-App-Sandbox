"""`translate` e `generic_mapper`: falha da fonte de dados vira código, mensagem e status HTTP.

Cenários:
- `translate`: cada erro da fonte de dados leva o próprio código, as mensagens e o status da tabela
  (sem internet 503, tempo esgotado 504, cota 429, sessão expirada 401, planilha inexistente 404,
  sem acesso 403, inesperado 502, ...);
- erro da fonte sem entrada na tabela cai em 500;
- `generic_mapper`: qualquer exceção vira `SERVER_ERROR`, 500, texto genérico ao usuário e tipo e texto no detalhe;
- `to_dict` expõe só código e as duas mensagens.

Fora deste arquivo: quando a falha acontece (`test_handler.py`) e a resposta HTTP (`test_server.py`).
"""

import pytest

from maria_cacau.backend.data_source.errors import _errors as ds
from maria_cacau.backend.errors import BackendError, generic_mapper, translate

CASES = [
    (ds.CredentialsFileNotFoundError("/x.json"), "DS01", 422),
    (ds.CredentialsSaveError(), "DS02", 500),
    (ds.CredentialsFileCorruptedError(), "DS03", 422),
    (ds.CredentialsFormatError(), "DS04", 422),
    (ds.InvalidCredentialsError(), "DS05", 401),
    (ds.NetworkUnavailableError(), "DS06", 503),
    (ds.NetworkTimeoutError(), "DS07", 504),
    (ds.TokenExpiredError(), "DS08", 401),
    (ds.SheetIdInvalidError(""), "DS09", 422),
    (ds.SheetNotFoundError(), "DS10", 404),
    (ds.SheetAccessDeniedError(), "DS11", 403),
    (ds.InvalidDateFormatError("x"), "DS12", 400),
    (ds.InvalidDateRangeError("2", "1"), "DS13", 400),
    (ds.ApiQuotaExceededError(), "DS14", 429),
    (ds.ApiUnexpectedResponseError(ValueError("x")), "DS15", 502),
    (ds.UnexpectedSheetStructureError(3, 2), "DS16", 502),
    (ds.PrewarmFailedError(ValueError("x")), "DS17", 503),
    (ds.DataSourceNotReadyError(), "DS18", 503),
    (ds.SheetColumnNotFoundError("tel"), "DS19", 502),
    (ds.SheetWriteError(ValueError("x")), "DS20", 502),
    (ds.SheetFieldNotWritableError({"a"}), "DS21", 500),
    (ds.OrderNotFoundError("1,0"), "DS22", 404),
]


class TestTranslate:
    @pytest.mark.parametrize(("error", "code", "status"), CASES, ids=[c[1] for c in CASES])
    def test_each_data_source_error_has_its_code_and_status(self, error: ds.DataSourceError, code: str, status: int) -> None:
        """Código e status esperados para cada falha conhecida; mensagens são as do próprio erro."""
        # Given / When
        result = translate(error)

        # Then
        assert (result.code, result.http_status) == (code, status)
        assert (result.user_message, result.dev_message) == (error.user_message, error.dev_message)

    def test_result_is_a_backend_error(self) -> None:
        """O resultado é um `BackendError`, que o servidor sabe responder."""
        # Given / When / Then
        assert isinstance(translate(ds.SheetNotFoundError()), BackendError)

    def test_unmapped_data_source_error_is_500(self) -> None:
        """Erro novo da fonte de dados, ainda fora da tabela, responde 500 e mantém o código."""

        class NewError(ds.DataSourceError):
            code = "DS99"
            user_message = "Novo."
            dev_message = "New."

        # Given / When
        result = translate(NewError())

        # Then
        assert (result.code, result.http_status) == ("DS99", 500)


class TestGenericMapper:
    @pytest.mark.parametrize(
        ("error", "dev"),
        [(RuntimeError("boom"), "RuntimeError: boom"), (KeyError("campo"), "KeyError: 'campo'")],
    )
    def test_any_exception_becomes_server_error(self, error: Exception, dev: str) -> None:
        """O usuário recebe texto genérico; tipo e texto da exceção ficam só no detalhe."""
        # Given / When
        result = generic_mapper(error)

        # Then
        assert result.code == "SERVER_ERROR"
        assert result.http_status == 500
        assert result.user_message == "Erro interno do servidor."
        assert result.dev_message == dev


class TestBackendErrorBody:
    def test_to_dict_has_only_code_and_messages(self) -> None:
        """O corpo da resposta traz código e as duas mensagens, sem o status."""
        # Given
        error = translate(ds.SheetNotFoundError())

        # When / Then
        assert error.to_dict() == {
            "code": "DS10",
            "user_message": "Planilha não encontrada.",
            "dev_message": "Spreadsheet not found.",
        }
