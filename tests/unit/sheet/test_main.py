"""Os comandos do gerador.

Cenários:
- rodar o gerador nunca usa o ambiente de produção do app;
- `fill` deixa todas as planilhas no estado inicial; `check` sai com 1 e aponta a que mudou;
- com o nome de uma planilha, só ela é tocada;
- `table` diz a data e o que cada pedido testa, sem abrir o Google;
- o certificado é gravado num arquivo novo, só do usuário; dentro de um repositório ou por cima de outro arquivo, não;
- erro de acesso sai com 1 e uma linha.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.mocks.google_sheet import FakeClient, FakeSheet, FakeTab
from tests.sheet import access, orders
from tests.sheet.__main__ import main

_ROOT = Path(access.__file__).resolve().parents[2]


@pytest.fixture
def sheets(monkeypatch: pytest.MonkeyPatch) -> dict[str, FakeSheet]:
    """As planilhas de `sheets.json`, recém-criadas."""
    found = {name: FakeSheet(name, FakeTab("Página1")) for name in access.sheet_ids()}
    client = FakeClient({identifier: found[name] for name, identifier in access.sheet_ids().items()})
    monkeypatch.setattr(access, "connect", lambda: client)
    return found


class TestEnvironment:
    def test_generator_never_runs_as_production(self):
        # Given
        code = "import tests.sheet; from maria_cacau.core.environment import ENVIRONMENT; print(ENVIRONMENT)"
        environ = {**os.environ, "MC_ENVIRONMENT": "prod"}

        # When
        result = subprocess.run([sys.executable, "-c", code], cwd=_ROOT, env=environ, check=True, capture_output=True, text=True)

        # Then
        assert result.stdout.strip() == "test"


class TestFillAndCheck:
    def test_filled_sheets_pass_the_check_and_a_change_is_caught(self, sheets: dict[str, FakeSheet], capsys):
        # When
        assert main(["fill"]) == 0
        clean = main(["check"])
        sheets[orders.OTHER].worksheet("Cadastro").values[1][0] = "0,0"
        capsys.readouterr()
        changed = main(["check"])

        # Then
        assert (clean, changed) == (0, 1)
        lines = capsys.readouterr().out.splitlines()
        assert lines[:2] == [f"{orders.MAIN}: no estado inicial", f"{orders.OTHER}: mudou"]
        assert "95001,0" in lines[2]

    def test_only_the_named_sheet_is_filled(self, sheets: dict[str, FakeSheet]):
        # When
        main(["fill", orders.OTHER])

        # Then
        assert sheets[orders.OTHER].tabs[0].values
        assert sheets[orders.MAIN].tabs[0].values == []


class TestTable:
    def test_shows_the_date_and_the_purpose_without_connecting(self, monkeypatch: pytest.MonkeyPatch, capsys):
        # Given
        monkeypatch.setattr(access, "connect", lambda: pytest.fail("conectou no Google"))

        # When
        code = main(["table", orders.OTHER])

        # Then
        assert code == 0
        assert capsys.readouterr().out.splitlines()[-1] == f"| 95001,0 | 08/12/2026 | {orders.PURPOSE['95001,0']} |"


class TestCertificate:
    @pytest.fixture(autouse=True)
    def key(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(access, "credentials", lambda: {"project_id": access.PROJECT})

    def test_is_written_to_a_new_private_file(self, tmp_path: Path):
        # Given
        target = tmp_path / "certificado.json"

        # When
        code = main(["certificate", str(target)])

        # Then
        assert code == 0
        assert json.loads(target.read_text(encoding="utf-8")) == {"project_id": access.PROJECT}
        if sys.platform != "win32":
            assert target.stat().st_mode & 0o777 == 0o600

    def test_is_refused_inside_a_repository_and_over_another_file(self, tmp_path: Path, capsys):
        # Given
        (tmp_path / "repo" / ".git").mkdir(parents=True)
        inside, existing = tmp_path / "repo" / "c.json", tmp_path / "existe.json"
        existing.write_text("meu", encoding="utf-8")

        # When
        codes = [main(["certificate", str(inside)]), main(["certificate", str(existing)])]

        # Then
        assert codes == [1, 1]
        assert not inside.exists() and existing.read_text(encoding="utf-8") == "meu"
        errors = capsys.readouterr().err.splitlines()
        assert len(errors) == 2 and all(line.startswith("erro: ") for line in errors)
