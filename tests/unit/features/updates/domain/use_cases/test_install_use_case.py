"""`InstallUpdateUseCase`: confere o arquivo baixado, extrai e abre o instalador do Windows.

Cenários:
- prepara o instalador e só então o abre; arquivo trocado no disco depois do download não é aberto;
- fora do Windows levanta `UpdateError` sem tentar rodar nada;
- no Windows monta o comando (instalador, opções silenciosas, log) e abre separado do app;
- se o job proíbe o breakaway, tenta de novo sem ele; falhando duas vezes levanta `UpdateError`;
- antes de abrir o instalador grava a marca da instalação; se o instalador não abre, a marca é apagada.

Fora deste arquivo: como conferir e extrair (data source) e quando instalar (viewmodel).
"""

from pathlib import Path
from types import SimpleNamespace

import pytest

from maria_cacau.core.environment import DATA_DIR
from maria_cacau.features.updates.constants import INSTALL_PENDING_NAME
from maria_cacau.features.updates.data import data_source as data_source_module
from maria_cacau.features.updates.data.data_source import UpdatesDataSource
from maria_cacau.features.updates.domain.errors import (
    UpdateError,
    UpdateVerificationError,
)
from maria_cacau.features.updates.domain.use_cases import InstallUpdateUseCase
from maria_cacau.features.updates.domain.use_cases import _install as use_case_module
from tests.mocks.updates import FakeServer, release_for, zip_of

_RELEASE = release_for(b'zip')


class _RepositoryStub:
    def prepare_installer(self, _release) -> Path:
        return Path('setup.exe')


@pytest.fixture
def use_case() -> InstallUpdateUseCase:
    use_case = InstallUpdateUseCase()
    use_case.repository = _RepositoryStub()
    return use_case


class _Popen:
    def __init__(self, fail_times: int = 0) -> None:
        self.calls: list[tuple[list[str], dict]] = []
        self._fail_times = fail_times

    def __call__(self, command: list[str], **kwargs: object) -> None:
        self.calls.append((command, kwargs))
        if len(self.calls) <= self._fail_times:
            raise OSError('job proíbe breakaway')


def _fake_subprocess(popen: _Popen) -> SimpleNamespace:
    return SimpleNamespace(Popen=popen, DETACHED_PROCESS=8, CREATE_NEW_PROCESS_GROUP=512, CREATE_BREAKAWAY_FROM_JOB=16777216)


def _download(monkeypatch: pytest.MonkeyPatch, payload: bytes):
    server = FakeServer()
    monkeypatch.setattr(data_source_module.requests, 'get', server.get)
    release = release_for(payload)
    server.serve_file(release, [payload])
    UpdatesDataSource().download(release, lambda _received: None, lambda: False)
    return release


class TestInstallUpdateUseCaseFile:
    def test_launches_the_installer_extracted_from_the_download(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Com o arquivo íntegro, o que abre é o instalador que estava no zip."""
        # Given
        use_case = InstallUpdateUseCase()
        release = _download(monkeypatch, zip_of({'Setup.exe': b'MZ-installer'}))
        launched = []
        monkeypatch.setattr(use_case, '_launch', lambda path: launched.append(path.read_bytes()))

        # When
        use_case.execute(release)

        # Then
        assert launched == [b'MZ-installer']

    def test_file_changed_on_disk_is_refused_before_launch(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Arquivo alterado depois do download não chega a ser extraído nem aberto."""
        # Given
        use_case = InstallUpdateUseCase()
        release = _download(monkeypatch, zip_of({'Setup.exe': b'MZ-installer'}))
        UpdatesDataSource()._zip.write_bytes(zip_of({'Setup.exe': b'MZ-tampered'}))
        launched = []
        monkeypatch.setattr(use_case, '_launch', launched.append)

        # When / Then
        with pytest.raises(UpdateVerificationError):
            use_case.execute(release)
        assert launched == []
        assert not UpdatesDataSource()._setup.exists()


class TestInstallUpdateUseCaseLaunch:
    @pytest.mark.parametrize('platform', ['darwin', 'linux'])
    def test_outside_windows_raises_update_error(
        self, use_case: InstallUpdateUseCase, monkeypatch: pytest.MonkeyPatch, platform: str
    ) -> None:
        """Fora do Windows a instalação falha com `UpdateError`, sem tentar rodar nada."""
        # Given
        popen = _Popen()
        monkeypatch.setattr(use_case_module, 'sys', SimpleNamespace(platform=platform))
        monkeypatch.setattr(use_case_module, 'subprocess', _fake_subprocess(popen))

        # When / Then
        with pytest.raises(UpdateError):
            use_case.execute(_RELEASE)
        assert popen.calls == []

    def test_windows_runs_the_installer_detached(self, use_case: InstallUpdateUseCase, monkeypatch: pytest.MonkeyPatch) -> None:
        """No Windows o comando leva o instalador, as opções silenciosas e o log."""
        # Given
        popen = _Popen()
        monkeypatch.setattr(use_case_module, 'sys', SimpleNamespace(platform='win32'))
        monkeypatch.setattr(use_case_module, 'subprocess', _fake_subprocess(popen))

        # When
        use_case.execute(_RELEASE)

        # Then
        command, kwargs = popen.calls[0]
        assert command[:5] == ['setup.exe', '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/CLOSEAPPLICATIONS']
        assert command[5].startswith('/LOG=') and command[5].endswith('update-install.log')
        assert kwargs['creationflags'] == 8 | 512 | 16777216

    def test_retries_without_breakaway(self, use_case: InstallUpdateUseCase, monkeypatch: pytest.MonkeyPatch) -> None:
        """Se o job proíbe o breakaway, tenta de novo sem ele."""
        # Given
        popen = _Popen(fail_times=1)
        monkeypatch.setattr(use_case_module, 'sys', SimpleNamespace(platform='win32'))
        monkeypatch.setattr(use_case_module, 'subprocess', _fake_subprocess(popen))

        # When
        use_case.execute(_RELEASE)

        # Then
        assert [call[1]['creationflags'] for call in popen.calls] == [8 | 512 | 16777216, 8 | 512]

    def test_two_failures_raise_update_error(self, use_case: InstallUpdateUseCase, monkeypatch: pytest.MonkeyPatch) -> None:
        """Se as duas tentativas falham, o erro é de atualização."""
        # Given
        popen = _Popen(fail_times=2)
        monkeypatch.setattr(use_case_module, 'sys', SimpleNamespace(platform='win32'))
        monkeypatch.setattr(use_case_module, 'subprocess', _fake_subprocess(popen))

        # When / Then
        with pytest.raises(UpdateError):
            use_case.execute(_RELEASE)
        assert len(popen.calls) == 2


class TestInstallUpdateUseCaseMarker:
    def test_marker_is_written_before_the_installer_opens(
        self, use_case: InstallUpdateUseCase, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Quando o instalador abre, a marca já está no disco com a versão de destino."""
        # Given
        seen_at_launch: list[bool] = []
        marker = DATA_DIR / INSTALL_PENDING_NAME
        monkeypatch.setattr(use_case, '_launch', lambda path: seen_at_launch.append(marker.exists()))

        # When
        use_case.execute(_RELEASE)

        # Then
        assert seen_at_launch == [True]
        assert '"target": "6.10.0"' in marker.read_text(encoding='utf-8')

    def test_marker_is_removed_when_the_installer_does_not_open(
        self, use_case: InstallUpdateUseCase, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Instalador que nem abriu já é falha na hora: a abertura seguinte não repete o aviso."""
        # Given
        monkeypatch.setattr(use_case_module, 'sys', SimpleNamespace(platform='linux'))

        # When / Then
        with pytest.raises(UpdateError):
            use_case.execute(_RELEASE)
        assert not (DATA_DIR / INSTALL_PENDING_NAME).exists()
