"""Rede do modo real: só o Google, e só para ler.

Cenários:
- HTTPS para a planilha, para a conta e para o token do Google passa; qualquer outro host, esquema ou sufixo parecido é
  recusado, inclusive o host escondido em credenciais na URL;
- escrever (POST, PUT, DELETE) só passa na obtenção do token;
- a conferência está no ponto por onde `requests`, `google-auth` e `gspread` fazem a chamada, então nenhum deles
  chega a um host que não seja do Google;
- a chamada permitida segue para o transporte original.
"""

import pytest
import requests
from google.auth import credentials as google_credentials
from google.auth import exceptions as google_exceptions
from google.auth.transport import requests as google_requests
from gspread.http_client import HTTPClient
from requests.adapters import HTTPAdapter

from tools.driver import real_network
from tools.driver.patching import Patches


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch, patches: Patches) -> list[tuple[str, str]]:
    """Troca o transporte por um que só anota, e instala a conferência por cima dele."""
    calls: list[tuple[str, str]] = []

    def transport(self, request, *args, **kwargs):
        calls.append((request.method, request.url))
        return "resposta"

    monkeypatch.setattr(HTTPAdapter, "send", transport)
    real_network.install(patches)
    return calls


def prepared(method: str, url: str) -> requests.PreparedRequest:
    return requests.Request(method, url).prepare()


class TestRealNetworkRules:
    @pytest.mark.parametrize(("method", "url"), [
        ("GET", "https://sheets.googleapis.com/v4/spreadsheets/abc"),
        ("GET", "https://www.googleapis.com/auth/x"),
        ("HEAD", "https://sheets.googleapis.com/v4/spreadsheets/abc"),
        ("POST", "https://oauth2.googleapis.com/token"),
        ("POST", "https://accounts.google.com/o/oauth2/token"),
        ("POST", "https://oauth2.google.com/token"),
        ("GET", "https://SHEETS.GoogleAPIs.com./v4/x"),
    ])
    def test_google_reads_and_token_requests_pass(self, method: str, url: str):
        # When / Then
        real_network.check(method, url)

    @pytest.mark.parametrize("url", [
        "https://graph.facebook.com/v26.0/123/events",
        "http://sheets.googleapis.com/v4/spreadsheets/abc",
        "https://evilgoogleapis.com/x",
        "https://googleapis.com.evil.example/x",
        "https://sheets.googleapis.com@evil.example/x",
        "https://evil.example/sheets.googleapis.com",
        "https://localhost/x",
        "https://127.0.0.1/x",
        "ftp://sheets.googleapis.com/x",
        "",
    ])
    def test_any_other_host_scheme_or_lookalike_is_refused(self, url: str):
        # When / Then
        with pytest.raises(real_network.NetworkRefusedError, match="só o Google"):
            real_network.check("GET", url)

    @pytest.mark.parametrize("method", ["POST", "PUT", "DELETE", "PATCH"])
    def test_writing_is_refused_outside_the_token_request(self, method: str):
        # When / Then
        with pytest.raises(real_network.NetworkRefusedError, match="só leitura"):
            real_network.check(method, "https://sheets.googleapis.com/v4/spreadsheets/abc/values:batchUpdate")


class TestRealNetworkInstalled:
    def test_requests_refuses_a_foreign_host_without_reaching_the_transport(self, sent: list):
        # When / Then
        with pytest.raises(requests.exceptions.ConnectionError):
            requests.post("https://graph.facebook.com/v26.0/1/events", data={"access_token": "x"}, timeout=1)
        assert sent == []

    def test_a_prepared_request_to_a_foreign_host_is_refused(self, sent: list):
        # When / Then
        with pytest.raises(real_network.NetworkRefusedError):
            HTTPAdapter().send(prepared("GET", "https://evil.example/destino"))
        assert sent == []

    def test_google_auth_refuses_a_foreign_host(self, sent: list):
        # Given
        transport = google_requests.Request()

        # When / Then
        with pytest.raises(google_exceptions.TransportError):
            transport(url="https://graph.facebook.com/token", method="POST")
        assert sent == []

    def test_gspread_refuses_a_foreign_host_and_a_write_to_google(self, sent: list):
        # Given
        client = HTTPClient(google_credentials.AnonymousCredentials())

        # When / Then
        with pytest.raises(real_network.NetworkRefusedError):
            client.session.request("GET", "https://graph.facebook.com/x")
        with pytest.raises(real_network.NetworkRefusedError):
            client.session.request("POST", "https://sheets.googleapis.com/v4/spreadsheets/abc:batchUpdate")
        assert sent == []

    def test_an_allowed_call_reaches_the_original_transport(self, sent: list):
        # When
        result = HTTPAdapter().send(prepared("GET", "https://sheets.googleapis.com/v4/spreadsheets/abc"))

        # Then
        assert result == "resposta" and sent == [("GET", "https://sheets.googleapis.com/v4/spreadsheets/abc")]
