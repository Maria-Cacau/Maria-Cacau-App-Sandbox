"""App de outra pasta (worktree) rodando com o driver deste repositório.

Cenários:
- a pasta precisa ter o pacote `maria_cacau`, senão é erro dizendo isso;
- `use` põe a pasta na frente do caminho de import, e é recusado depois de o app ter sido importado;
- a conferência lista o que o driver usa e a versão não tem, e passa quando tem tudo;
- `open` recusa `--source` com `--real`, recusa pasta sem app e entrega a pasta ao processo lançado;
- `open --source` mostra a pasta na saída.
"""

import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from tools.driver import cli, lifecycle, source
from tools.driver.protocol import DriverError


@pytest.fixture
def worktree(tmp_path: Path) -> Path:
    (tmp_path / "base" / "maria_cacau").mkdir(parents=True)
    (tmp_path / "base" / "maria_cacau" / "__init__.py").write_text("")
    return tmp_path / "base"


class TestSource:
    def test_folder_without_the_package_is_an_error(self, tmp_path: Path):
        # When / Then
        with pytest.raises(DriverError, match="não tem o pacote maria_cacau"):
            source.resolve(str(tmp_path))

    def test_use_puts_the_folder_first_on_the_import_path(self, worktree: Path, monkeypatch: pytest.MonkeyPatch):
        # Given
        monkeypatch.setattr(sys, "path", list(sys.path))
        monkeypatch.delitem(sys.modules, "maria_cacau")

        # When
        source.use(source.resolve(str(worktree)))

        # Then
        assert sys.path[0] == str(worktree.resolve())

    def test_use_after_the_app_was_imported_is_an_error(self, worktree: Path):
        # When / Then
        with pytest.raises(DriverError, match="já foi importado"):
            source.use(worktree)

    def test_check_lists_what_the_version_lacks(self, worktree: Path, monkeypatch: pytest.MonkeyPatch):
        # Given
        monkeypatch.setattr(source, "NEEDED", (*source.NEEDED, ("maria_cacau.core.bus", "inexistente"), ("maria_cacau.sumiu", "x")))

        # When / Then
        with pytest.raises(DriverError, match=r"maria_cacau\.core\.bus\.inexistente, maria_cacau\.sumiu\.x"):
            source.check(worktree)

    def test_check_passes_when_the_version_has_everything(self, worktree: Path):
        # When / Then
        source.check(worktree)

    def test_check_lists_a_missing_bus_signal(self, worktree: Path, monkeypatch: pytest.MonkeyPatch):
        # Given
        monkeypatch.setattr(source, "_SIGNALS", ("request_started", "sinal_novo"))

        # When / Then
        with pytest.raises(DriverError, match=r"bus\.bus\.sinal_novo"):
            source.check(worktree)


@pytest.fixture
def launched(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> list:
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(tmp_path))
    calls: list = []

    def stop(directory, real_dir, app_dir):
        calls.append((real_dir, app_dir))
        raise DriverError("parou aqui")

    monkeypatch.setattr(lifecycle, "_launch", stop)
    return calls


class TestOpenWithSource:
    def test_source_with_real_is_refused(self, worktree: Path, launched: list):
        # When / Then
        with pytest.raises(DriverError, match="--source não vale com --real"):
            lifecycle.open_session("um", real=True, app=str(worktree))
        assert launched == []

    def test_folder_without_the_app_is_refused_before_launching(self, tmp_path: Path, launched: list):
        # When / Then
        with pytest.raises(DriverError, match="não tem o pacote"):
            lifecycle.open_session("um", app=str(tmp_path))
        assert launched == []

    def test_the_folder_is_handed_to_the_launched_process(self, worktree: Path, launched: list):
        # When
        with pytest.raises(DriverError, match="parou aqui"):
            lifecycle.open_session("um", app=str(worktree))

        # Then
        assert launched == [(None, worktree.resolve())]

    def test_launch_adds_the_source_to_the_runner_arguments(self, worktree: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
        # Given
        seen: dict = {}
        monkeypatch.setattr(subprocess, "Popen", lambda argv, **options: seen.update(argv=argv, **options))
        directory = tmp_path / "sessao"
        directory.mkdir()

        # When
        lifecycle._launch(directory, None, worktree)

        # Then
        assert seen["argv"][-2:] == ["--source", str(worktree)]
        assert seen["cwd"] == lifecycle._REPO_ROOT

    def test_cli_open_shows_the_source_folder(self, monkeypatch: pytest.MonkeyPatch, capsys, worktree: Path):
        # Given
        monkeypatch.setattr(lifecycle, "open_session", lambda name, real=False, app=None: lifecycle.State(name, True, 42, {"window": [1, 2]}))

        # When
        code = cli.main(["open", "--session", "antes", "--source", str(worktree)])

        # Then
        assert code == 0 and f"app de {worktree}" in capsys.readouterr().out

    def test_cli_open_source_with_real_exits_with_the_refusal(self, capsys, worktree: Path):
        # When
        code = cli.main(["open", "--real", "--source", str(worktree)])

        # Then
        assert code == 1 and "--source não vale com --real" in capsys.readouterr().err
