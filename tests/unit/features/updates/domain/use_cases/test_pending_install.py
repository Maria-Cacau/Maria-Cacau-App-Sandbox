"""`PendingInstall`: a marca que separa instalador que falhou de atualização concluída.

Cenários:
- gravar: a marca guarda a versão de destino, a em uso e a hora, na pasta de dados;
- sem marca: nada a resolver;
- reaberto dentro da carência (o instalador pode estar trocando os arquivos): marca fica, nada a avisar;
- depois da carência: app na versão de antes é não aplicada; na versão de destino é aplicada; em
  qualquer outra versão só descarta;
- a marca é apagada depois da carência, inclusive quando está ilegível (nada a resolver);
- falha ao gravar a marca não levanta: a instalação segue sem aviso futuro.

Fora deste arquivo: o log e o aviso ao usuário (viewmodel) e a abertura do instalador (instalação).
"""

import json
from types import SimpleNamespace

import pytest

from maria_cacau.core.environment import DATA_DIR
from maria_cacau.features.updates.constants import (INSTALL_GRACE,
                                                    INSTALL_PENDING_NAME)
from maria_cacau.features.updates.domain.models import ReleaseModel
from maria_cacau.features.updates.domain.use_cases import (InstallOutcome,
                                                           PendingInstall)
from maria_cacau.features.updates.domain.use_cases import \
    _pending_install as module
from tests.mocks.updates import fake_app_info

_RELEASE = ReleaseModel('6.10.0', 'https://x/a', 'a' * 64, 200)
_FILE = DATA_DIR / INSTALL_PENDING_NAME


def _running(monkeypatch: pytest.MonkeyPatch, version: str) -> None:
    monkeypatch.setattr(module, 'APP_INFO', fake_app_info(version))


def _now(monkeypatch: pytest.MonkeyPatch, seconds: float) -> None:
    monkeypatch.setattr(module, 'time', SimpleNamespace(time=lambda: seconds))


class TestPendingInstallRecord:
    def test_marker_holds_the_target_and_the_current_version(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """A marca diz para onde o app ia e de onde saiu."""
        # Given
        _running(monkeypatch, '6.9.0')
        _now(monkeypatch, 1000.0)

        # When
        PendingInstall().record(_RELEASE)

        # Then
        assert json.loads(_FILE.read_text(encoding='utf-8')) == {
            'target': '6.10.0', 'current': '6.9.0', 'created_at': 1000.0,
        }

    def test_write_failure_does_not_raise(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Sem permissão para gravar, a instalação continua."""
        # Given
        _running(monkeypatch, '6.9.0')
        pending = PendingInstall()
        pending._file = DATA_DIR / 'nao-existe' / INSTALL_PENDING_NAME

        # When
        pending.record(_RELEASE)

        # Then
        assert not pending._file.exists()


class TestPendingInstallResolve:
    def _installed(self, monkeypatch: pytest.MonkeyPatch, after: float = INSTALL_GRACE + 1) -> None:
        """Grava a marca às 1000 s e avança o relógio `after` segundos."""
        _running(monkeypatch, '6.9.0')
        _now(monkeypatch, 1000.0)
        PendingInstall().record(_RELEASE)
        _now(monkeypatch, 1000.0 + after)

    def test_without_marker_there_is_nothing_to_resolve(self) -> None:
        """Abertura normal: nenhum resultado."""
        # When
        outcome = PendingInstall().resolve()

        # Then
        assert outcome is None

    def test_reopened_inside_the_grace_period_keeps_the_marker_and_says_nothing(
        self, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """O instalador pode ainda estar trocando os arquivos: nem falha nem sucesso, a marca fica."""
        # Given
        self._installed(monkeypatch, after=INSTALL_GRACE - 1)

        # When
        outcome = PendingInstall().resolve()

        # Then
        assert outcome is None
        assert _FILE.exists()

    def test_same_version_after_the_grace_period_means_not_applied(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Passada a carência, o app na versão de antes é falha e a marca some."""
        # Given
        self._installed(monkeypatch)

        # When
        outcome = PendingInstall().resolve()

        # Then
        assert outcome is InstallOutcome.NOT_APPLIED
        assert not _FILE.exists()

    def test_target_version_means_the_update_was_applied(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """O app abriu na versão de destino: atualização aplicada e a marca some."""
        # Given
        self._installed(monkeypatch)
        _running(monkeypatch, '6.10.0')

        # When
        outcome = PendingInstall().resolve()

        # Then
        assert outcome is InstallOutcome.APPLIED
        assert not _FILE.exists()

    def test_any_other_version_only_discards_the_marker(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Nem a de antes nem a de destino (ex.: instalou uma terceira): sem aviso, marca apagada."""
        # Given
        self._installed(monkeypatch)
        _running(monkeypatch, '6.11.0')

        # When
        outcome = PendingInstall().resolve()

        # Then
        assert outcome is None
        assert not _FILE.exists()

    @pytest.mark.parametrize('content', [
        'não é json', '[]', '{"target": "6.10.0", "current": "6.9.0"}',
    ])
    def test_unreadable_marker_resolves_to_nothing_and_is_removed(self, content: str) -> None:
        """Marca corrompida (ou sem a hora) não gera aviso e não fica no disco."""
        # Given
        _FILE.write_text(content, encoding='utf-8')

        # When
        outcome = PendingInstall().resolve()

        # Then
        assert outcome is None
        assert not _FILE.exists()
