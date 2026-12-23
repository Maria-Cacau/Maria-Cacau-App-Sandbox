"""Acesso às planilhas de teste.

Cenários:
- a chave vem da variável de ambiente, e sem ela do chaveiro;
- sem chave, com valor que não é base64 de JSON, ou com a chave de outro projeto, nada segue e o erro diz por quê, sem
  mostrar a chave;
- a conexão usa essa chave, e o projeto aceito é só o de teste;
- a planilha cujo título não é o esperado não é aberta para escrita.
"""

import base64
import json

import pytest

from tests.mocks.google_sheet import FakeClient, FakeSheet
from tools.sheet import access, orders


def encoded(data: object) -> str:
    return base64.b64encode(json.dumps(data).encode()).decode()


@pytest.fixture(autouse=True)
def empty_keychain(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(access, "_from_keychain", lambda: "")


class TestCredentials:
    def test_environment_comes_before_the_keychain(
        self, monkeypatch: pytest.MonkeyPatch
    ):
        # Given
        monkeypatch.setattr(
            access,
            "_from_keychain",
            lambda: encoded({"project_id": access.PROJECT, "from": "keychain"}),
        )
        environ = {
            access.KEY: encoded({"project_id": access.PROJECT, "from": "environment"})
        }

        # When / Then
        assert access.credentials(environ)["from"] == "environment"
        assert access.credentials({})["from"] == "keychain"

    @pytest.mark.parametrize(
        ("value", "message"),
        [
            ("", "Sem a chave"),
            ("isto não é base64", "não é o JSON"),
            (base64.b64encode(b"texto").decode(), "não é o JSON"),
            (encoded(["lista"]), "não é do projeto"),
            (
                encoded({"project_id": "projeto-da-loja", "private_key": "SEGREDO"}),
                "não é do projeto",
            ),
        ],
    )
    def test_unusable_key_is_refused_without_showing_it(self, value: str, message: str):
        # When
        with pytest.raises(access.SheetAccessError, match=message) as error:
            access.credentials({access.KEY: value})

        # Then
        assert "SEGREDO" not in str(error.value)


class TestConnect:
    def test_uses_the_test_account_with_permission_to_write(
        self, monkeypatch: pytest.MonkeyPatch
    ):
        # Given
        calls: list[tuple] = []
        monkeypatch.setattr(
            access,
            "_from_keychain",
            lambda: encoded({"project_id": "maria-cacau-teste"}),
        )
        monkeypatch.setattr(
            access.gspread,
            "service_account_from_dict",
            lambda data, scopes: calls.append((data, scopes)),
        )

        # When
        access.connect()

        # Then
        assert calls == [
            (
                {"project_id": "maria-cacau-teste"},
                ["https://www.googleapis.com/auth/spreadsheets"],
            )
        ]


class TestOpenSheet:
    def test_sheet_with_another_title_is_refused(self):
        # Given
        identifier = access.sheet_ids()[orders.MAIN]
        right, wrong = FakeSheet(orders.MAIN), FakeSheet("Pedidos da loja")

        # When / Then
        assert access.open_sheet(FakeClient({identifier: right}), orders.MAIN) is right
        with pytest.raises(access.SheetAccessError, match="Pedidos da loja"):
            access.open_sheet(FakeClient({identifier: wrong}), orders.MAIN)
