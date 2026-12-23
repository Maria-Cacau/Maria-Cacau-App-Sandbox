"""`AuthService`: liga e desliga a fonte de dados com as credenciais do app.

Cenários:
- `connect` com planilha: credenciais e id chegam à fonte, nessa ordem;
- `connect` sem planilha (`None`): só as credenciais, a planilha não é tocada;
- `connect` com planilha em branco `""`: o id é repassado (a fonte é quem recusa);
- `disconnect`: limpa as credenciais e só elas.

Fora deste arquivo: status HTTP e corpo (`test_route.py`) e a validação das credenciais (`test_handler.py`).
"""

import pytest

from maria_cacau_backend.features.auth import service as service_module
from maria_cacau_backend.features.auth.service import AuthService


class DataSourceSpy:
    """Spy: anota cada chamada da fonte de dados, na ordem."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, object]] = []

    def set_credentials(self, credentials: dict) -> None:
        self.calls.append(("set_credentials", credentials))

    def set_sheet(self, sheet_id: str) -> None:
        self.calls.append(("set_sheet", sheet_id))

    def clear_credentials(self) -> None:
        self.calls.append(("clear_credentials", None))


@pytest.fixture
def source(monkeypatch: pytest.MonkeyPatch) -> DataSourceSpy:
    spy = DataSourceSpy()
    monkeypatch.setattr(service_module, "data_source", spy)
    return spy


class TestAuthServiceConnect:
    @pytest.mark.parametrize(
        ("credentials", "sheet_id"),
        [
            ({"type": "service_account"}, "planilha-17"),
            ({"client_email": "a@b"}, "x23"),
        ],
    )
    def test_credentials_and_sheet_reach_the_source_in_order(
        self, source: DataSourceSpy, credentials: dict, sheet_id: str
    ) -> None:
        """Credenciais primeiro, depois a planilha."""
        # When
        AuthService().connect(credentials, sheet_id)

        # Then
        assert source.calls == [
            ("set_credentials", credentials),
            ("set_sheet", sheet_id),
        ]

    def test_without_sheet_only_credentials_are_set(
        self, source: DataSourceSpy
    ) -> None:
        """Sem id de planilha a escolhida antes não é tocada."""
        # When
        AuthService().connect({"type": "service_account"}, None)

        # Then
        assert source.calls == [("set_credentials", {"type": "service_account"})]

    def test_blank_sheet_id_is_still_passed_on(self, source: DataSourceSpy) -> None:
        """Só `None` pula a planilha: texto vazio vai à fonte, que o recusa."""
        # When
        AuthService().connect({"type": "service_account"}, "")

        # Then
        assert source.calls == [
            ("set_credentials", {"type": "service_account"}),
            ("set_sheet", ""),
        ]


class TestAuthServiceDisconnect:
    def test_disconnect_clears_only_the_credentials(
        self, source: DataSourceSpy
    ) -> None:
        """Desconectar tira as credenciais e mantém a planilha escolhida."""
        # When
        AuthService().disconnect()

        # Then
        assert source.calls == [("clear_credentials", None)]
