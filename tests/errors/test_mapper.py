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

from maria_cacau_backend.data_source.errors import _errors as ds
from maria_cacau_backend.errors import BackendError, generic_mapper, translate

CASES = [
    (
        ds.CredentialsFileNotFoundError("/x.json"),
        "DS01",
        422,
        "Arquivo de credenciais não encontrado.",
    ),
    (ds.CredentialsSaveError(), "DS02", 500, "Erro ao salvar as credenciais."),
    (
        ds.CredentialsFileCorruptedError(),
        "DS03",
        422,
        "Arquivo de credenciais inválido.",
    ),
    (ds.CredentialsFormatError(), "DS04", 422, "Formato das credenciais inválido."),
    (
        ds.InvalidCredentialsError(),
        "DS05",
        401,
        "Credenciais inválidas ou recusadas pelo Google.",
    ),
    (ds.NetworkUnavailableError(), "DS06", 503, "Sem conexão com a internet."),
    (
        ds.NetworkTimeoutError(),
        "DS07",
        504,
        "A conexão demorou demais. Tente novamente.",
    ),
    (ds.TokenExpiredError(), "DS08", 401, "Sessão expirada. Reconecte as credenciais."),
    (ds.SheetIdInvalidError(""), "DS09", 422, "ID da planilha inválido."),
    (ds.SheetNotFoundError(), "DS10", 404, "Planilha não encontrada."),
    (
        ds.SheetAccessDeniedError(),
        "DS11",
        403,
        "Sem permissão para acessar a planilha.",
    ),
    (
        ds.InvalidDateFormatError("x"),
        "DS12",
        400,
        "Formato de data inválido. Use DD/MM/AAAA.",
    ),
    (
        ds.InvalidDateRangeError("2", "1"),
        "DS13",
        400,
        "Período inválido: a data final é anterior à inicial.",
    ),
    (
        ds.ApiQuotaExceededError(),
        "DS14",
        429,
        "Limite de requisições atingido. Tente em alguns minutos.",
    ),
    (
        ds.ApiUnexpectedResponseError(ValueError("x")),
        "DS15",
        502,
        "Resposta inesperada da API.",
    ),
    (
        ds.UnexpectedSheetStructureError(3, 2),
        "DS16",
        502,
        "Estrutura da planilha incompatível.",
    ),
    (
        ds.PrewarmFailedError(ValueError("x")),
        "DS17",
        503,
        "Erro ao inicializar a conexão com a planilha.",
    ),
    (
        ds.DataSourceNotReadyError(),
        "DS18",
        503,
        "Planilha ou certificado não configurados.",
    ),
    (
        ds.SheetColumnNotFoundError("tel"),
        "DS19",
        502,
        "A planilha não tem a coluna esperada. Confirme com quem administra.",
    ),
    (
        ds.SheetWriteError(ValueError("x")),
        "DS20",
        502,
        "Erro ao gravar o status na planilha.",
    ),
    (
        ds.SheetFieldNotWritableError({"a"}),
        "DS21",
        500,
        "Erro interno: campo não pode ser alterado.",
    ),
    (ds.OrderNotFoundError("1,0"), "DS22", 404, "Pedido não encontrado na planilha."),
]


class TestTranslate:
    @pytest.mark.parametrize(
        ("error", "code", "status", "user_message"),
        CASES,
        ids=[c[1] for c in CASES],
    )
    def test_each_data_source_error_has_its_code_and_status(
        self, error: ds.DataSourceError, code: str, status: int, user_message: str
    ) -> None:
        """Código, status e texto ao usuário (literal) de cada falha conhecida; o detalhe é o do próprio erro."""
        # Given / When
        result = translate(error)

        # Then
        assert (result.code, result.http_status) == (code, status)
        assert result.user_message == user_message
        assert result.dev_message == error.dev_message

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
        [
            (RuntimeError("boom"), "RuntimeError: boom"),
            (KeyError("campo"), "KeyError: 'campo'"),
        ],
    )
    def test_any_exception_becomes_server_error(
        self, error: Exception, dev: str
    ) -> None:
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
