"""Conferência de isolamento do processo do app antes de importar qualquer coisa do app.

Cenários:
- ambiente completo passa;
- ambiente sem uma trava impede a abertura, com a lista do que falta;
- no macOS, sandbox que não está ativo impede a abertura.
"""

import sys
from pathlib import Path

import pytest

from tools.driver import isolation, runner
from tools.driver.protocol import DriverError


@pytest.fixture
def session_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    directory = tmp_path / "sessao"
    environment = isolation.build_environment({}, directory)
    monkeypatch.setattr(runner.os, "environ", environment)
    monkeypatch.setattr(isolation, "sandbox_active", lambda connect=None: True)
    return directory


class TestRunnerIsolation:
    def test_complete_environment_passes(self, session_dir: Path):
        # When / Then
        runner._check_isolation(session_dir)

    def test_missing_lock_blocks_the_start_and_lists_the_problems(
        self, session_dir: Path, monkeypatch: pytest.MonkeyPatch
    ):
        # Given
        monkeypatch.setitem(runner.os.environ, "MC_ENVIRONMENT", "prod")
        monkeypatch.delitem(runner.os.environ, "PYTHON_KEYRING_BACKEND")

        # When / Then
        with pytest.raises(DriverError, match=r"MC_ENVIRONMENT.*PYTHON_KEYRING_BACKEND"):
            runner._check_isolation(session_dir)

    @pytest.mark.skipif(sys.platform != "darwin", reason="o sandbox só é exigido no macOS")
    def test_inactive_sandbox_blocks_the_start_on_macos(self, session_dir: Path, monkeypatch: pytest.MonkeyPatch):
        # Given
        monkeypatch.setattr(isolation, "sandbox_active", lambda connect=None: False)

        # When / Then
        with pytest.raises(DriverError, match="sandbox"):
            runner._check_isolation(session_dir)
