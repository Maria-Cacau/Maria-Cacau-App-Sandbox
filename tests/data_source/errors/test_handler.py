"""Tradução das falhas do Google Sheets e da rede em erros da fonte de dados (`_handler.py`), nas peças
que o app usa: `handle_api` e `_guard.authentication` e as validações.

Cenários de `handle_api` (leitura e escrita): 429 vira cota; outro status do Google vira resposta
inesperada e descarta o estado reaproveitado (e funciona em objeto sem esse gancho); planilha inexistente e sem permissão ao abrir; sessão expirada, sem
internet (inclusive falha ao renovar o token) e tempo esgotado têm erro próprio; exceção desconhecida passa
intacta; o retorno da função decorada é preservado.

Cenários de `_guard`: arquivo de credenciais ausente (com o caminho) e falha ao salvar (só `OSError`); credencial corrompida, sem campos, sem internet na autenticação e recusa genérica;
validação de credenciais, id de planilha, data, período e campos graváveis (fronteiras incluídas).

Fora deste arquivo: o caminho real de abertura da planilha pelo gspread (`test_sheet_failures.py`), o status
HTTP de cada erro (`test_mapper.py`).
"""

import json

import google.auth.exceptions
import gspread
import pytest
import requests

from maria_cacau_backend.data_source.errors import _errors as ds
from maria_cacau_backend.data_source.errors._handler import _guard, handle_api


class FakeResponse:
    """Mock: resposta HTTP do Google com o status dado, no formato que o gspread lê."""

    def __init__(self, status_code: int) -> None:
        self.status_code = status_code
        self.text = ""

    def json(self) -> dict:
        return {"error": {"code": self.status_code, "message": "falha", "status": "X"}}


def api_error(status_code: int) -> gspread.exceptions.APIError:
    return gspread.exceptions.APIError(FakeResponse(status_code))


class Reader:
    """Mock: objeto com estado reaproveitado que levanta a exceção dada e anota o descarte."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.discarded = 0

    def on_api_error(self) -> None:
        self.discarded += 1

    @handle_api
    def read(self) -> str:
        if self.error is not None:
            raise self.error
        return "linhas"


class TestHandleApi:
    def test_success_returns_function_result(self) -> None:
        """Sem falha, o valor da função passa."""
        # Given / When / Then
        assert Reader().read() == "linhas"

    def test_quota_429_is_quota_error_and_keeps_state(self) -> None:
        """429 é cota estourada; o estado da leitura não é descartado."""
        # Given
        reader = Reader(api_error(429))

        # When
        with pytest.raises(ds.ApiQuotaExceededError):
            reader.read()

        # Then
        assert reader.discarded == 0

    @pytest.mark.parametrize("status", [400, 403, 404, 500, 503])
    def test_other_google_status_is_unexpected_response_and_discards_state(
        self, status: int
    ) -> None:
        """Outro status do Google é resposta inesperada com a causa, e o estado é descartado."""
        # Given
        cause = api_error(status)
        reader = Reader(cause)

        # When
        with pytest.raises(ds.ApiUnexpectedResponseError) as error:
            reader.read()

        # Then
        assert error.value.cause is cause
        assert reader.discarded == 1

    def test_unexpected_response_on_object_without_discard_hook(self) -> None:
        """Objeto sem `on_api_error` também é traduzido, sem erro extra."""

        # Given
        class Plain:
            @handle_api
            def read(self) -> None:
                raise api_error(500)

        # When / Then
        with pytest.raises(ds.ApiUnexpectedResponseError):
            Plain().read()

    @pytest.mark.parametrize(
        ("raised", "expected"),
        [
            (google.auth.exceptions.RefreshError("expirou"), ds.TokenExpiredError),
            (requests.exceptions.ConnectionError(), ds.NetworkUnavailableError),
            (requests.exceptions.ReadTimeout(), ds.NetworkTimeoutError),
            (requests.exceptions.ConnectTimeout(), ds.NetworkTimeoutError),
            (google.auth.exceptions.TransportError(), ds.NetworkUnavailableError),
        ],
    )
    def test_session_and_network_failures_have_own_error(
        self, raised: Exception, expected: type
    ) -> None:
        """Sessão expirada, sem internet e tempo esgotado viram cada um o seu erro."""
        # Given
        reader = Reader(raised)

        # When / Then
        with pytest.raises(expected):
            reader.read()

    def test_unknown_exception_passes_untouched(self) -> None:
        """O que não é conhecido sobe como veio, para o servidor tratar como inesperado."""
        # Given
        reader = Reader(ZeroDivisionError("x"))

        # When / Then
        with pytest.raises(ZeroDivisionError):
            reader.read()


class TestGuardContexts:
    @pytest.mark.parametrize(
        ("raised", "expected"),
        [
            (json.JSONDecodeError("x", "", 0), ds.CredentialsFileCorruptedError),
            (KeyError("private_key"), ds.CredentialsFormatError),
            (google.auth.exceptions.TransportError(), ds.NetworkUnavailableError),
            (ValueError("recusada"), ds.InvalidCredentialsError),
        ],
    )
    def test_authentication_failures(self, raised: Exception, expected: type) -> None:
        """JSON quebrado, campo faltando, sem internet e recusa têm cada um o seu erro."""
        # Given / When / Then
        with pytest.raises(expected), _guard.authentication():
            raise raised

    def test_authentication_without_failure_passes(self) -> None:
        """Sem exceção, o bloco roda normalmente."""
        # Given
        done = []

        # When
        with _guard.authentication():
            done.append(True)

        # Then
        assert done == [True]


class TestGuardStorageContexts:
    @pytest.mark.parametrize("path", ["/a/credenciais.json", "/outra/pasta/x.json"])
    def test_missing_file_is_credentials_file_not_found_with_its_path(
        self, path: str
    ) -> None:
        """Arquivo inexistente vira DS01 e o erro guarda o caminho pedido."""
        # Given / When
        with (
            pytest.raises(ds.CredentialsFileNotFoundError) as raised,
            _guard.credentials_file(path),
        ):
            raise FileNotFoundError(path)

        # Then
        assert raised.value.path == path
        assert isinstance(raised.value.__cause__, FileNotFoundError)

    def test_other_error_in_credentials_file_passes_untouched(self) -> None:
        """Só o arquivo ausente é traduzido."""
        # Given / When / Then
        with pytest.raises(PermissionError), _guard.credentials_file("/x.json"):
            raise PermissionError("negado")

    def test_credentials_file_without_failure_passes(self) -> None:
        """Sem exceção, o bloco roda normalmente."""
        # Given
        done = []

        # When
        with _guard.credentials_file("/x.json"):
            done.append(True)

        # Then
        assert done == [True]

    @pytest.mark.parametrize(
        "raised", [OSError("disco cheio"), PermissionError("negado")]
    )
    def test_os_error_on_save_is_credentials_save_error(self, raised: OSError) -> None:
        """Falha de disco, ou subclasse dela, vira DS02."""
        # Given / When / Then
        with pytest.raises(ds.CredentialsSaveError) as error, _guard.local_storage():
            raise raised
        assert error.value.__cause__ is raised

    def test_non_os_error_on_save_passes_untouched(self) -> None:
        """Só `OSError` é traduzido."""
        # Given / When / Then
        with pytest.raises(ValueError), _guard.local_storage():
            raise ValueError("outro")


class TestGuardValidations:
    @pytest.mark.parametrize("credentials", [{}, None])
    def test_empty_credentials_are_rejected(self, credentials: dict | None) -> None:
        """Credencial vazia ou ausente tem formato inválido."""
        # Given / When / Then
        with pytest.raises(ds.CredentialsFormatError):
            _guard.validate_credentials(credentials)

    def test_filled_credentials_are_accepted(self) -> None:
        """Qualquer conteúdo preenchido passa; o Google decide se vale."""
        # Given / When / Then
        _guard.validate_credentials({"a": 1})

    @pytest.mark.parametrize("sheet_id", ["", " ", "\t\n", None])
    def test_blank_sheet_id_is_rejected(self, sheet_id: str | None) -> None:
        """Id vazio, em branco ou ausente é inválido e o erro guarda o valor recebido."""
        # Given / When
        with pytest.raises(ds.SheetIdInvalidError) as error:
            _guard.validate_sheet_id(sheet_id)

        # Then
        assert error.value.sheet_id == sheet_id

    @pytest.mark.parametrize("sheet_id", ["abc", " abc "])
    def test_filled_sheet_id_is_accepted(self, sheet_id: str) -> None:
        """Id com conteúdo passa, com ou sem espaços ao redor."""
        # Given / When / Then
        _guard.validate_sheet_id(sheet_id)

    @pytest.mark.parametrize("value", ["13/12/2026", "13/12/26", " 13/12/2026 "])
    def test_valid_date_is_accepted(self, value: str) -> None:
        """Os dois formatos da planilha, com ou sem espaços, são aceitos."""
        # Given / When / Then
        _guard.validate_date(value)

    @pytest.mark.parametrize(
        "value", ["", "2026-12-13", "31/02/2026", "ontem", "13/13/2026", None]
    )
    def test_invalid_date_is_rejected_with_value(self, value: str | None) -> None:
        """Data ilegível ou inexistente é rejeitada e o erro guarda o texto recebido."""
        # Given / When
        with pytest.raises(ds.InvalidDateFormatError) as error:
            _guard.validate_date(value)

        # Then
        assert error.value.value == value

    @pytest.mark.parametrize(
        ("start", "end"),
        [
            ("01/12/2026", "13/12/2026"),
            ("13/12/2026", "13/12/2026"),
            ("01/12/26", "13/12/2026"),
            ("31/12/2025", "01/01/2026"),
        ],
    )
    def test_range_with_end_on_or_after_start_is_accepted(
        self, start: str, end: str
    ) -> None:
        """Mesmo dia e dias seguintes valem, inclusive na virada do ano e com formatos misturados."""
        # Given / When / Then
        _guard.validate_date_range(start, end)

    @pytest.mark.parametrize(
        ("start", "end"),
        [
            ("13/12/2026", "12/12/2026"),
            ("13/12/2026", "13/12/2025"),
            ("01/01/2026", "31/12/2025"),
            ("13/12/26", "01/12/2026"),
        ],
    )
    def test_range_with_end_before_start_is_rejected(
        self, start: str, end: str
    ) -> None:
        """Fim antes do início é rejeitado, de um dia a um ano antes, e o erro guarda as duas datas."""
        # Given / When
        with pytest.raises(ds.InvalidDateRangeError) as error:
            _guard.validate_date_range(start, end)

        # Then
        assert (error.value.start, error.value.end) == (start, end)

    @pytest.mark.parametrize(
        "fields",
        [
            {"meta status": "ok"},
            {"meta dt envio": "x"},
            {"meta status": "a", "meta dt envio": "b"},
            {},
        ],
    )
    def test_writable_fields_are_accepted(self, fields: dict) -> None:
        """Só as colunas liberadas para escrita passam (e nenhum campo também)."""
        # Given / When / Then
        _guard.validate_writable_fields(fields)

    @pytest.mark.parametrize(
        ("fields", "invalid"),
        [
            ({"tel": "1"}, {"tel"}),
            ({"meta status": "ok", "tel": "1", "total": "2"}, {"tel", "total"}),
        ],
    )
    def test_other_fields_are_rejected_and_listed(
        self, fields: dict, invalid: set
    ) -> None:
        """Um campo fora da lista basta para recusar; o erro lista só os não liberados."""
        # Given / When
        with pytest.raises(ds.SheetFieldNotWritableError) as error:
            _guard.validate_writable_fields(fields)

        # Then
        assert error.value.fields == invalid
