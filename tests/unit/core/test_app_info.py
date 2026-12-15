"""`core/app_info.py`: de onde veio o executável em execução.

Cenários:
- só `branch == "main"` é canal STABLE; outra branch, inclusive parecida (`Main`, `main-hotfix`), é DEV;
- commit guardado com 7 caracteres, data lida do ISO, versão do app;
- sem `app_info.json`, JSON inválido, campo ausente, data inválida ou conteúdo que não é objeto: DEV sem origem.

Fora deste arquivo: quem grava o `app_info.json` (`scripts/write_app_info.py`).
"""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from maria_cacau import __version__
from maria_cacau.core import app_info
from maria_cacau.core.app_info import AppChannel

_asked: list[str] = []


def _use_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, content: str | None) -> None:
    target = tmp_path / 'app_info.json'
    if content is not None:
        target.write_text(content, encoding='utf-8')
    _asked.clear()

    def asset(name: str) -> str:
        _asked.append(name)
        return str(target)

    monkeypatch.setattr(app_info, 'asset', asset)


def _raw(**overrides: str) -> str:
    data = {'branch': 'main', 'commit': '0123456789abcdef', 'built_at': '2026-03-05T10:20:30+00:00'}
    data.update(overrides)
    return json.dumps(data)


_SOURCE = (AppChannel.DEV, None, None, None)


class TestReadAppInfo:
    def test_main_branch_is_stable_with_its_origin(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        """Executável da main: canal estável, commit curto, data e versão do app."""
        # Given
        _use_file(monkeypatch, tmp_path, _raw())

        # When
        info = app_info._read_app_info()

        # Then
        assert _asked == ['app_info.json']
        assert info == app_info.AppInfo(__version__, AppChannel.STABLE, 'main', '0123456',
                                       datetime(2026, 3, 5, 10, 20, 30, tzinfo=UTC))

    @pytest.mark.parametrize('branch', ['develop', 'Main', 'main-hotfix', 'release/main', 'feature/x', 'MAIN', ''])
    def test_any_other_branch_is_dev(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, branch: str) -> None:
        """Só a branch exata `main` produz executável de produção."""
        # Given
        _use_file(monkeypatch, tmp_path, _raw(branch=branch))

        # When
        info = app_info._read_app_info()

        # Then
        assert (info.channel, info.branch) == (AppChannel.DEV, branch)

    @pytest.mark.parametrize(('commit', 'expected'), [('abc', 'abc'), ('abcdef1', 'abcdef1'), ('abcdef12', 'abcdef1'), ('', '')])
    def test_commit_is_cut_at_seven(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
                                    commit: str, expected: str) -> None:
        """Hash curto fica como está; o longo é cortado em 7."""
        # Given
        _use_file(monkeypatch, tmp_path, _raw(commit=commit))

        # When
        info = app_info._read_app_info()

        # Then
        assert info.commit == expected

    @pytest.mark.parametrize('content', [
        None,
        '',
        '{not json',
        '[]',
        '"main"',
        'null',
        json.dumps({'commit': 'abc', 'built_at': '2026-03-05T10:20:30+00:00'}),
        json.dumps({'branch': 'main', 'built_at': '2026-03-05T10:20:30+00:00'}),
        json.dumps({'branch': 'main', 'commit': 'abc'}),
        _raw(built_at='ontem'),
        json.dumps({'branch': 'main', 'commit': 'abc', 'built_at': None}),
    ])
    def test_missing_or_unreadable_file_is_dev_without_origin(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, content: str | None
    ) -> None:
        """Sem origem confiável o app roda como código-fonte e nunca se atualiza."""
        # Given
        _use_file(monkeypatch, tmp_path, content)

        # When
        info = app_info._read_app_info()

        # Then
        assert (info.channel, info.branch, info.commit, info.built_at) == _SOURCE
        assert info.version == __version__
