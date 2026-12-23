"""Planilha do modo real: só leitura no Google e escrita recusada no processo.

Cenários:
- o cliente do Google é criado com o escopo `spreadsheets.readonly`, e só com ele;
- gravar um pedido pela fonte de dados é recusado com mensagem clara, sem tocar na planilha;
- `batch_update` do gspread e qualquer chamada que não seja de leitura ao cliente HTTP são recusados;
- a leitura segue para o cliente original.
"""

import gspread
import pytest
from google.oauth2.service_account import Credentials
from gspread.http_client import HTTPClient
from gspread.worksheet import Worksheet
from maria_cacau_backend import Environment
from maria_cacau_backend._runtime import runtime
from maria_cacau_backend.data_source import _google_sheets as google_sheets
from maria_cacau_backend.data_source import data_source
from maria_cacau_backend.data_source._viewmodel import _SheetsViewModel

from tools.driver import real_sheets
from tools.driver.patching import Patches
from tools.driver.real_errors import SheetWriteRefusedError

READONLY = "https://www.googleapis.com/auth/spreadsheets.readonly"


@pytest.fixture
def installed(monkeypatch: pytest.MonkeyPatch, patches: Patches) -> Patches:
    monkeypatch.setattr(HTTPClient, "request", lambda self, method, *args, **kwargs: f"leu {method}")
    real_sheets.install(patches)
    return patches


class FakeHttp:
    request = None


class FakeClient:
    http_client = FakeHttp()


class TestRealSheets:
    def test_google_client_is_created_with_the_read_only_scope(self, installed: Patches, monkeypatch: pytest.MonkeyPatch):
        # Given
        scopes: list[list[str]] = []
        monkeypatch.setattr(runtime, "environment", Environment.PROD)
        monkeypatch.setattr(Credentials, "from_service_account_info", staticmethod(lambda info, scopes: scopes_of(info, scopes)))
        monkeypatch.setattr(google_sheets, "track_api_usage", lambda http_client: None)
        monkeypatch.setattr(gspread, "authorize", lambda creds: FakeClient())

        def scopes_of(info: dict, requested: list[str]) -> object:
            scopes.append(requested)
            return object()

        # When
        google_sheets._create_client({"type": "service_account"})

        # Then
        assert scopes == [[READONLY]]

    def test_writing_an_order_is_refused_with_a_clear_message_before_reaching_the_sheet(
        self, installed: Patches, monkeypatch: pytest.MonkeyPatch
    ):
        # Given
        monkeypatch.setattr(_SheetsViewModel, "update_order", lambda *args: pytest.fail("a planilha foi gravada"))

        # When
        with pytest.raises(SheetWriteRefusedError) as refused:
            data_source.update_order("90001", {"Meta Status": "Enviado"})

        # Then
        assert "só leitura" in refused.value.user_message
        assert refused.value.http_status == 403 and refused.value.code == "RD01"

    def test_gspread_batch_update_is_refused(self, installed: Patches):
        # When / Then
        with pytest.raises(SheetWriteRefusedError):
            Worksheet.batch_update(object(), [{"range": "A1", "values": [["x"]]}])

    @pytest.mark.parametrize("method", ["post", "put", "delete", "patch", "POST"])
    def test_any_http_call_that_is_not_a_read_is_refused(self, installed: Patches, method: str):
        # When / Then
        with pytest.raises(SheetWriteRefusedError):
            HTTPClient.request(object(), method, "https://sheets.googleapis.com/v4/spreadsheets/abc:batchUpdate")

    @pytest.mark.parametrize("method", ["get", "GET", "head"])
    def test_reads_reach_the_original_client(self, installed: Patches, method: str):
        # When / Then
        assert HTTPClient.request(object(), method, "https://sheets.googleapis.com/v4/spreadsheets/abc") == f"leu {method}"
