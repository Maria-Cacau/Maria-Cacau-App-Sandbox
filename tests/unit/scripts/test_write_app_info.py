"""`scripts/write_app_info.py`: grava a origem do executável só dentro do CI.

Cenários:
- o destino é `app_info.json` na pasta de assets do app;
- sem `GITHUB_REF_NAME` (ou vazio) nada é gravado e o código de saída é 0;
- no CI grava branch, commit e data de agora (com fuso);
- sem `GITHUB_SHA` o commit fica vazio;
- o arquivo gravado pela branch `main` é lido pelo app como canal estável, e o de outra branch como dev.

Fora deste arquivo: a leitura em si (`core/app_info.py`).
"""

import importlib.util
import json
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType

import pytest

import maria_cacau
from maria_cacau.core import app_info

_SCRIPT = Path(__file__).resolve().parents[3] / 'scripts' / 'write_app_info.py'


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location('write_app_info', _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def script(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> ModuleType:
    module = _load()
    monkeypatch.setattr(module, 'TARGET', tmp_path / 'app_info.json')
    monkeypatch.delenv('GITHUB_REF_NAME', raising=False)
    monkeypatch.delenv('GITHUB_SHA', raising=False)
    return module


class TestWriteAppInfo:
    def test_target_is_the_file_the_app_reads(self) -> None:
        """O arquivo gravado é `app_info.json`, na pasta de assets do pacote do app."""
        # Given
        target = _load().TARGET

        # When
        parts = (target.name, target.parent)

        # Then
        assert parts == ('app_info.json', Path(maria_cacau.__file__).resolve().parent / 'assets')

    @pytest.mark.parametrize('ref', [None, ''])
    def test_outside_ci_writes_nothing(self, script: ModuleType, monkeypatch: pytest.MonkeyPatch,
                                       ref: str | None) -> None:
        """Sem branch informada o app trata a ausência do arquivo como canal dev."""
        # Given
        if ref is not None:
            monkeypatch.setenv('GITHUB_REF_NAME', ref)

        # When
        code = script.main()

        # Then
        assert code == 0
        assert not script.TARGET.exists()

    def test_in_ci_writes_branch_commit_and_time(self, script: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
        """O JSON leva branch, commit inteiro e a hora do build em UTC."""
        # Given
        monkeypatch.setenv('GITHUB_REF_NAME', 'develop')
        monkeypatch.setenv('GITHUB_SHA', '0123456789abcdef0123')
        before = datetime.now(UTC)

        # When
        code = script.main()

        # Then
        info = json.loads(script.TARGET.read_text(encoding='utf-8'))
        built_at = datetime.fromisoformat(info['built_at'])
        assert code == 0
        assert (info['branch'], info['commit']) == ('develop', '0123456789abcdef0123')
        assert built_at.utcoffset().total_seconds() == 0
        assert before <= built_at <= datetime.now(UTC)

    def test_missing_sha_leaves_commit_empty(self, script: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
        """Sem SHA o commit é string vazia, não ausente."""
        # Given
        monkeypatch.setenv('GITHUB_REF_NAME', 'main')

        # When
        script.main()

        # Then
        assert json.loads(script.TARGET.read_text(encoding='utf-8'))['commit'] == ''

    @pytest.mark.parametrize(('branch', 'channel'), [('main', app_info.AppChannel.STABLE), ('develop', app_info.AppChannel.DEV)])
    def test_written_file_is_read_back_by_the_app(
        self, script: ModuleType, monkeypatch: pytest.MonkeyPatch, branch: str, channel: app_info.AppChannel
    ) -> None:
        """O que o build grava é o que o app lê: só a main vira estável."""
        # Given
        monkeypatch.setenv('GITHUB_REF_NAME', branch)
        monkeypatch.setenv('GITHUB_SHA', 'abcdef123456')
        script.main()
        monkeypatch.setattr(app_info, 'asset', lambda _name: str(script.TARGET))

        # When
        info = app_info._read_app_info()

        # Then
        assert (info.channel, info.branch, info.commit) == (channel, branch, 'abcdef1')
