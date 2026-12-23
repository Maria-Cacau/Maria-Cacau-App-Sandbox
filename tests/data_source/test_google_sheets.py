"""`GoogleSheetsDataSource`: o que o resto do app pede da planilha, sobre a planilha falsa de teste.

Cenários:
- pronta com credenciais e planilha, na ordem que vierem; depois de limpar uma delas e dar de novo só a outra, não;
- credencial vazia e planilha em branco são recusadas e deixam a fonte como estava;
- pedidos de um dia, de um período (primeiro e último dia incluídos) e por número (ausente é `None`);
- data inválida e período invertido recusados;
- título alternativo da data chega com o nome canônico nas três buscas;
- gravação só nas duas colunas do Meta, entre todas as colunas conhecidas;
- escolha do cliente: em produção autentica no Google com as credenciais e escopo certos, mede a cota e
  nunca usa a planilha falsa; em teste usa só a falsa e nunca o Google.

Fora deste arquivo: o que a leitura faz por baixo (`test_viewmodel.py`), erros do Google e a cota.
"""

import pytest

from maria_cacau_backend import Environment, testing
from maria_cacau_backend._runtime import runtime
from maria_cacau_backend.data_source import SheetCols, _google_sheets
from maria_cacau_backend.data_source._google_sheets import GoogleSheetsDataSource
from maria_cacau_backend.data_source._viewmodel import _SheetsViewModel
from maria_cacau_backend.data_source.errors._errors import (
    CredentialsFormatError,
    InvalidDateFormatError,
    InvalidDateRangeError,
    SheetFieldNotWritableError,
    SheetIdInvalidError,
)
from tests.mocks.sheet import SheetBuilder

CREDENTIALS = {"type": "service_account"}


@pytest.fixture(autouse=True)
def no_prewarm(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sem a thread de pré-aquecimento: a primeira leitura carrega o cabeçalho."""
    monkeypatch.setattr(_SheetsViewModel, "prewarm", lambda self: None)


@pytest.fixture
def source() -> GoogleSheetsDataSource:
    source = GoogleSheetsDataSource()
    source.set_credentials(CREDENTIALS)
    source.set_sheet("planilha-de-teste")
    return source


def numbers(rows: list[dict]) -> list[str]:
    return [
        row[SheetCols.ORDER] for row in rows if row[SheetCols.ORDER].startswith("900")
    ]


class TestIsReady:
    @pytest.mark.parametrize("credentials_first", [True, False])
    def test_ready_with_credentials_and_sheet_in_any_order(
        self, credentials_first: bool
    ) -> None:
        """A fonte fica pronta quando as duas pontas chegam, qualquer que seja a primeira."""
        # Given
        source = GoogleSheetsDataSource()

        # When
        if credentials_first:
            source.set_credentials(CREDENTIALS)
            source.set_sheet("planilha-de-teste")
        else:
            source.set_sheet("planilha-de-teste")
            source.set_credentials(CREDENTIALS)

        # Then
        assert source.is_ready() is True

    def test_clearing_credentials_makes_it_not_ready(
        self, source: GoogleSheetsDataSource
    ) -> None:
        # Given / When
        source.clear_credentials()

        # Then
        assert source.is_ready() is False

    def test_clearing_sheet_makes_it_not_ready(
        self, source: GoogleSheetsDataSource
    ) -> None:
        # Given / When
        source.clear_sheet()

        # Then
        assert source.is_ready() is False

    def test_sheet_given_again_after_clearing_credentials_stays_not_ready(
        self, source: GoogleSheetsDataSource
    ) -> None:
        """Sem credenciais, escolher a planilha de novo não deixa a fonte pronta."""
        # Given
        source.clear_credentials()

        # When
        source.set_sheet("planilha-de-teste")

        # Then
        assert source.is_ready() is False

    def test_credentials_given_again_after_clearing_sheet_stay_not_ready(
        self, source: GoogleSheetsDataSource
    ) -> None:
        """Sem planilha escolhida, reconectar não deixa a fonte pronta."""
        # Given
        source.clear_sheet()

        # When
        source.set_credentials(CREDENTIALS)

        # Then
        assert source.is_ready() is False

    def test_empty_credentials_are_refused(self) -> None:
        # Given
        source = GoogleSheetsDataSource()
        source.set_sheet("planilha-de-teste")

        # When / Then
        with pytest.raises(CredentialsFormatError):
            source.set_credentials({})
        assert source.is_ready() is False

    @pytest.mark.parametrize("sheet_id", ["   "])
    def test_blank_sheet_id_is_refused(self, sheet_id: str) -> None:
        # Given
        source = GoogleSheetsDataSource()
        source.set_credentials(CREDENTIALS)

        # When / Then
        with pytest.raises(SheetIdInvalidError):
            source.set_sheet(sheet_id)
        assert source.is_ready() is False


class TestFetch:
    def test_orders_of_a_day(self, source: GoogleSheetsDataSource) -> None:
        # Given / When
        result = source.fetch_orders_by_date("08/12/2026")

        # Then
        assert numbers(result) == ["90002,0", "90003,0"]

    def test_period_includes_first_and_last_day(
        self, source: GoogleSheetsDataSource
    ) -> None:
        """De 08/12 a 21/12: as pontas entram, o dia de fora de cada lado não."""
        # Given / When
        result = source.fetch_orders_by_period("08/12/2026", "21/12/2026")

        # Then
        assert numbers(result) == ["90002,0", "90003,0", "90004,0", "90005,0"]

    def test_period_of_one_day(self, source: GoogleSheetsDataSource) -> None:
        # Given / When
        result = source.fetch_orders_by_period("15/12/26", "15/12/26")

        # Then
        assert numbers(result) == ["90004,0"]

    @pytest.mark.parametrize("date", ["31/02/2026"])
    def test_invalid_date_is_refused(
        self, source: GoogleSheetsDataSource, date: str
    ) -> None:
        # Given / When / Then
        with pytest.raises(InvalidDateFormatError):
            source.fetch_orders_by_date(date)

    @pytest.mark.parametrize(
        ("start", "end"), [("08/12/2026", "xx"), ("xx", "08/12/2026")]
    )
    def test_invalid_period_date_is_refused_on_either_side(
        self, source: GoogleSheetsDataSource, start: str, end: str
    ) -> None:
        # Given / When / Then
        with pytest.raises(InvalidDateFormatError):
            source.fetch_orders_by_period(start, end)

    def test_period_with_end_before_start_is_refused(
        self, source: GoogleSheetsDataSource
    ) -> None:
        # Given / When / Then
        with pytest.raises(InvalidDateRangeError):
            source.fetch_orders_by_period("09/12/2026", "08/12/2026")

    @pytest.mark.parametrize(
        "read",
        [
            lambda source: source.fetch_orders_by_date("07/12/2026"),
            lambda source: source.fetch_orders_by_period("06/12/2026", "08/12/2026"),
            lambda source: [source.fetch_order_by_number("90001")],
        ],
        ids=["by_date", "by_period", "by_number"],
    )
    def test_alternative_date_title_arrives_with_canonical_name(
        self, monkeypatch: pytest.MonkeyPatch, read
    ) -> None:
        """A coluna "Data Postagem" é lida como "data" por quem consome a fonte, em qualquer das buscas."""
        # Given
        builder = SheetBuilder([["Pedido", "Data Postagem"], ["90001,0", "07/12/2026"]])
        monkeypatch.setattr(
            _google_sheets, "_create_client", lambda credentials: builder.client
        )
        source = GoogleSheetsDataSource()
        source.set_credentials(CREDENTIALS)
        source.set_sheet("planilha")

        # When
        result = read(source)

        # Then
        assert result == [
            {SheetCols.ORDER: "90001,0", SheetCols.DELIVERY_DATE: "07/12/2026"}
        ]

    def test_missing_order_by_number_is_none(
        self, source: GoogleSheetsDataSource
    ) -> None:
        # Given / When
        result = source.fetch_order_by_number("99999")

        # Then
        assert result is None


class TestUpdateOrder:
    def test_meta_columns_are_written(self, source: GoogleSheetsDataSource) -> None:
        # Given / When
        source.update_order(
            "90004",
            {SheetCols.META_STATUS: "Enviado", SheetCols.META_SENT: "13/12/2026"},
        )

        # Then
        result = source.fetch_order_by_number("90004,0")
        assert result[SheetCols.META_STATUS] == "Enviado"
        assert result[SheetCols.META_SENT] == "13/12/2026"

    def test_only_the_two_meta_columns_are_writable(
        self, source: GoogleSheetsDataSource
    ) -> None:
        """Entre todas as colunas conhecidas, só o Status e a data do Meta aceitam gravação."""
        # Given
        accepted = []

        # When
        for column in SheetCols:
            try:
                source.update_order("90004", {column: "x"})
            except SheetFieldNotWritableError:
                continue
            accepted.append(str(column))

        # Then
        assert accepted == ["meta status", "meta dt envio"]


class ClientFactorySpies:
    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.real_client = type("RealClient", (), {"http_client": object()})()
        self.fake_client = object()
        self.credentials_calls: list[tuple[dict, list[str]]] = []
        self.authorize_calls: list[object] = []
        self.usage_calls: list[object] = []
        self.fake_calls = 0
        outer = self

        class CredentialsSpy:
            @staticmethod
            def from_service_account_info(info: dict, scopes: list[str]) -> str:
                outer.credentials_calls.append((info, scopes))
                return "creds"

        def authorize(creds: object) -> object:
            self.authorize_calls.append(creds)
            return self.real_client

        def fake_client_factory() -> object:
            self.fake_calls += 1
            return self.fake_client

        monkeypatch.setattr(_google_sheets, "Credentials", CredentialsSpy)
        monkeypatch.setattr(_google_sheets.gspread, "authorize", authorize)
        monkeypatch.setattr(_google_sheets, "track_api_usage", self.usage_calls.append)
        monkeypatch.setattr(testing, "create_sheets_client", fake_client_factory)


@pytest.fixture
def spies(monkeypatch: pytest.MonkeyPatch) -> ClientFactorySpies:
    return ClientFactorySpies(monkeypatch)


class TestCreateClient:
    def test_production_authorizes_against_google(
        self, monkeypatch: pytest.MonkeyPatch, spies: ClientFactorySpies
    ) -> None:
        """Em produção o cliente é o do Google, autenticado com as credenciais e o escopo de planilhas."""
        # Given
        monkeypatch.setattr(runtime, "environment", Environment.PROD)

        # When
        client = _google_sheets._create_client(CREDENTIALS)

        # Then
        assert client is spies.real_client
        assert spies.credentials_calls == [
            (CREDENTIALS, ["https://www.googleapis.com/auth/spreadsheets"])
        ]
        assert spies.authorize_calls == ["creds"]
        assert spies.usage_calls == [spies.real_client.http_client]
        assert spies.fake_calls == 0

    def test_test_environment_uses_only_the_fake_client(
        self, monkeypatch: pytest.MonkeyPatch, spies: ClientFactorySpies
    ) -> None:
        """Em teste o cliente é o falso e o Google nunca é chamado."""
        # Given
        monkeypatch.setattr(runtime, "environment", Environment.TEST)

        # When
        client = _google_sheets._create_client(CREDENTIALS)

        # Then
        assert client is spies.fake_client
        assert spies.fake_calls == 1
        assert spies.credentials_calls == []
        assert spies.authorize_calls == []
        assert spies.usage_calls == []
