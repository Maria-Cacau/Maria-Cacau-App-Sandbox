"""`environment`: ambiente de execução e pasta de dados.

Cenários:
- ambiente: sem variável é produção; `prod` e `test` valem; qualquer outro valor (inclusive outra
  caixa e vazio) interrompe com a mensagem que lista as opções;
- pasta de dados: em produção é `~/.mariacacau`, sem ser criada; em teste é uma pasta nova a cada
  chamada, nunca a de produção, e registrada para sumir ao sair;
- descarte: fecha o log antes de apagar a pasta com o conteúdo, e pasta que já não existe não levanta.

Fora deste arquivo: o valor que o processo de teste já carregou ao importar o módulo.
"""

import shutil
from pathlib import Path

import pytest

from maria_cacau.core import environment
from maria_cacau.core.environment import AppEnvironment


class TestEnvironmentResolve:
    def test_unset_is_production(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Sem a variável, o app roda como produção."""
        # Given
        monkeypatch.delenv("MC_ENVIRONMENT", raising=False)

        # When / Then
        assert environment._resolve_environment() is AppEnvironment.PROD

    @pytest.mark.parametrize(("value", "expected"), [
        ("prod", AppEnvironment.PROD),
        ("test", AppEnvironment.TEST),
    ])
    def test_known_values(self, monkeypatch: pytest.MonkeyPatch, value: str, expected: AppEnvironment) -> None:
        """Os dois valores conhecidos."""
        # Given
        monkeypatch.setenv("MC_ENVIRONMENT", value)

        # When / Then
        assert environment._resolve_environment() is expected

    @pytest.mark.parametrize("value", ["dev", "TEST", "Prod", "", " test"])
    def test_unknown_value_stops_with_the_options(self, monkeypatch: pytest.MonkeyPatch, value: str) -> None:
        """Valor desconhecido não cai em produção: levanta listando as opções."""
        # Given
        monkeypatch.setenv("MC_ENVIRONMENT", value)

        # When
        with pytest.raises(ValueError) as error:
            environment._resolve_environment()

        # Then
        assert str(error.value) == (
            f"MC_ENVIRONMENT={value!r} é inválido. Use um destes: prod, test"
        )


class TestEnvironmentDataDir:
    def test_production_is_the_home_folder_and_is_not_created(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
    ) -> None:
        """Em produção a pasta é `~/.mariacacau`, só calculada."""
        # Given
        monkeypatch.setattr(environment, "ENVIRONMENT", AppEnvironment.PROD)
        monkeypatch.setattr(Path, "home", lambda: tmp_path)

        # When
        path = environment._resolve_data_dir()

        # Then
        assert path == tmp_path / ".mariacacau"
        assert not path.exists()

    def test_test_environment_uses_a_new_discardable_folder(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
    ) -> None:
        """Em teste a pasta é nova a cada chamada, distinta da de produção, e agendada para sumir."""
        # Given
        monkeypatch.setattr(environment, "ENVIRONMENT", AppEnvironment.TEST)
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        registered: list[tuple] = []
        monkeypatch.setattr(environment.atexit, "register", lambda *args: registered.append(args))

        # When
        first = environment._resolve_data_dir()
        second = environment._resolve_data_dir()

        # Then
        try:
            assert first.is_dir() and second.is_dir()
            assert first != second
            assert first.name.startswith("mariacacau-test-")
            assert first != tmp_path / ".mariacacau"
            assert registered == [(environment._discard, first), (environment._discard, second)]
        finally:
            shutil.rmtree(first, ignore_errors=True)
            shutil.rmtree(second, ignore_errors=True)


class TestEnvironmentDiscard:
    def test_closes_the_log_before_removing_the_folder_and_its_content(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
    ) -> None:
        """O log fecha com a pasta ainda de pé; depois ela some com o que tinha dentro."""
        # Given
        folder = tmp_path / "dados"
        (folder / "sub").mkdir(parents=True)
        (folder / "sub" / "arquivo.txt").write_text("x", encoding="utf-8")
        existed_when_log_closed: list[bool] = []
        monkeypatch.setattr(environment.logging, "shutdown", lambda: existed_when_log_closed.append(folder.exists()))

        # When
        environment._discard(folder)

        # Then
        assert existed_when_log_closed == [True]
        assert not folder.exists()

    def test_missing_folder_does_not_raise(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        """Pasta que já sumiu não atrapalha a saída."""
        # Given
        monkeypatch.setattr(environment.logging, "shutdown", lambda: None)

        # When / Then
        environment._discard(tmp_path / "nao-existe")
