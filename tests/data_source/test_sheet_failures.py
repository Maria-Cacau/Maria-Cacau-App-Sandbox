"""Falhas do Google no caminho que o app usa: `GET /orders` até a planilha, com o cliente gspread real e uma
sessão HTTP falsa que responde ou levanta o que o Google/rede levantaria.

Cenários:
- planilha inexistente (404) responde DS10/404 e sem permissão (403) responde DS11/403;
- 429 ao abrir a planilha responde DS14/429; outro status do Google, DS15/502;
- sem internet (`ConnectionError`) responde DS06/503 e tempo de leitura esgotado DS07/504; tempo de conexão
  esgotado DS07 e falha de transporte ao renovar o token DS06;
- período com espaços ao redor das datas é aceito como a data avulsa.

Fora deste arquivo: a tradução isolada de cada exceção (`test_handler.py`) e o status de cada erro (`test_mapper.py`).
"""

import google.auth.exceptions
import gspread
import pytest
import requests

from maria_cacau_backend import Environment, HTTPRequest
from maria_cacau_backend._server import BackendServer
from maria_cacau_backend.data_source._google_sheets import GoogleSheetsDataSource
from maria_cacau_backend.data_source._viewmodel import _SheetsViewModel
from maria_cacau_backend.features.orders import repository
from maria_cacau_backend.features.orders import route as orders_route


class FakeReply:
    """Mock: resposta HTTP do Google com o status e o erro dados, como o gspread a lê."""

    def __init__(self, status_code: int, message: str = "falha") -> None:
        self.status_code = status_code
        self.ok = status_code < 400
        self.text = message
        self._message = message

    def json(self) -> dict:
        return {
            "error": {"code": self.status_code, "message": self._message, "status": "X"}
        }


class FakeSession:
    """Mock: sessão HTTP do gspread; devolve a resposta dada ou levanta a exceção dada."""

    def __init__(
        self, reply: FakeReply | None = None, error: Exception | None = None
    ) -> None:
        self._reply, self._error = reply, error

    def request(self, **kwargs: object) -> FakeReply:
        if self._error is not None:
            raise self._error
        return self._reply


class RecordingVM:
    """Mock: planilha que anota as datas pedidas."""

    def __init__(self) -> None:
        self.dates: set[str] | None = None

    def fetch(self, dates: set[str]) -> list[dict]:
        self.dates = dates
        return []


def use_sheet(monkeypatch: pytest.MonkeyPatch, session: FakeSession) -> None:
    client = gspread.Client(auth=None, session=session)
    source = GoogleSheetsDataSource()
    source._vm = _SheetsViewModel(client, "sheet-id")
    monkeypatch.setattr(orders_route, "data_source", source)
    monkeypatch.setattr(repository, "data_source", source)


def list_orders() -> tuple[int, dict]:
    response = BackendServer(Environment.TEST).execute(
        HTTPRequest(path="/orders", params={"start": "01/12/2026", "end": "13/12/2026"})
    )
    return response.status_code, response.json()


class TestSheetOpeningFailures:
    @pytest.mark.parametrize(
        ("status", "code", "http"),
        [
            (404, "DS10", 404),
            (403, "DS11", 403),
            (429, "DS14", 429),
            (500, "DS15", 502),
        ],
    )
    def test_google_status_on_open_becomes_its_error(
        self, monkeypatch, status: int, code: str, http: int
    ) -> None:
        """Cada status do Google ao abrir a planilha responde o seu código e o seu status HTTP."""
        # Given
        use_sheet(monkeypatch, FakeSession(reply=FakeReply(status)))

        # When
        result = list_orders()

        # Then
        assert (result[0], result[1]["code"]) == (http, code)

    @pytest.mark.parametrize(
        ("raised", "code", "http"),
        [
            (requests.exceptions.ConnectionError(), "DS06", 503),
            (requests.exceptions.ReadTimeout(), "DS07", 504),
            (requests.exceptions.ConnectTimeout(), "DS07", 504),
            (google.auth.exceptions.TransportError(), "DS06", 503),
        ],
    )
    def test_network_failure_on_open_becomes_its_error(
        self, monkeypatch, raised: Exception, code: str, http: int
    ) -> None:
        """Sem internet e tempo esgotado respondem o seu código, inclusive na conexão e no token."""
        # Given
        use_sheet(monkeypatch, FakeSession(error=raised))

        # When
        result = list_orders()

        # Then
        assert (result[0], result[1]["code"]) == (http, code)


class TestPeriodWithSpaces:
    def test_period_with_surrounding_spaces_is_accepted(self) -> None:
        """Como a data avulsa, o período aceita espaços ao redor e pede os dias de 01 a 03."""
        # Given
        source = GoogleSheetsDataSource()
        source._vm = RecordingVM()

        # When
        source.fetch_orders_by_period(" 01/12/2026 ", " 03/12/2026 ")

        # Then
        assert source._vm.dates == {"01/12/2026", "02/12/2026", "03/12/2026"}
