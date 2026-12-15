"""`UpdatesUseCase`: o que a verificação decide e o que fica no disco.

Cenários:
- `pending`: arquivo baixado mais novo que o app é devolvido; igual, mais antigo ou sem arquivo
  (e o arquivo é apagado quando não serve mais);
- `check`: release mais nova e sem arquivo é AVAILABLE; com o arquivo dela já baixado é READY;
  arquivo de outra versão ou de outro hash não vale, e a mais nova é oferecida para download;
  release igual ou mais antiga é UP_TO_DATE e apaga o arquivo;
- a última verificação só muda quando o manifesto é lido com sucesso.

Fora deste arquivo: validação do manifesto, download e extração (repository) e a instalação.
"""

import io
import zipfile
from datetime import UTC, datetime, timedelta, timezone

import pytest
import requests

from maria_cacau.features.updates.constants import MANIFEST_URL
from maria_cacau.features.updates.data import data_source as data_source_module
from maria_cacau.features.updates.data.data_source import UpdatesDataSource
from maria_cacau.features.updates.domain.errors import UpdateError
from maria_cacau.features.updates.domain.models import UpdateState
from maria_cacau.features.updates.domain.use_cases import UpdatesUseCase
from maria_cacau.features.updates.domain.use_cases import \
    _updates as use_case_module
from tests.mocks.updates import (ASSET_URL, FakeServer, fake_app_info,
                                 frozen_now, release_for)

_PAYLOAD = b'zip-bytes-' * 30


def _zip_of(content: bytes) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as archive:
        archive.writestr('Setup.exe', content)
    return buffer.getvalue()


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> FakeServer:
    fake = FakeServer()
    monkeypatch.setattr(data_source_module.requests, 'get', fake.get)
    monkeypatch.setattr(use_case_module, 'APP_INFO', fake_app_info('6.9.0'))
    return fake


def _download(server: FakeServer, use_case: UpdatesUseCase, payload: bytes = _PAYLOAD, version: str = '6.10.0'):
    release = release_for(payload, version, ASSET_URL.replace('v6.10.0', f'v{version}'))
    server.serve_file(release, [payload])
    use_case.download(release, lambda _received: None, lambda: False)
    return release


class TestUpdatesUseCasePending:
    def test_newer_file_is_returned(self, server: FakeServer) -> None:
        """Arquivo de versão acima da em execução fica à espera da instalação."""
        # Given
        use_case = UpdatesUseCase()
        release = _download(server, use_case)

        # When
        pending = use_case.pending()

        # Then
        assert pending == release

    @pytest.mark.parametrize('installed', ['6.10.0', '6.11.0', '7.0.0'])
    def test_file_already_installed_or_older_is_deleted(self, server: FakeServer,
                                                         monkeypatch: pytest.MonkeyPatch, installed: str) -> None:
        """App na versão baixada (ou além): o instalador não serve mais e some do disco."""
        # Given
        use_case = UpdatesUseCase()
        _download(server, use_case)
        monkeypatch.setattr(use_case_module, 'APP_INFO', fake_app_info(installed))

        # When
        pending = use_case.pending()

        # Then
        assert pending is None
        assert use_case.repository.read_ready() is None
        assert not UpdatesDataSource()._zip.exists()

    def test_without_file_is_none(self, server: FakeServer) -> None:
        """Nada baixado, nada pendente."""
        # When
        pending = UpdatesUseCase().pending()

        # Then
        assert pending is None


class TestUpdatesUseCaseCheck:
    def test_newer_release_without_file_is_available(self, server: FakeServer) -> None:
        """6.10.0 contra 6.9.0 é oferecida para download."""
        # Given
        release = release_for(_PAYLOAD)
        server.serve_manifest(release)

        # When
        status = UpdatesUseCase().check()

        # Then
        assert (status.state, status.release) == (UpdateState.AVAILABLE, release)

    def test_newer_release_with_its_file_is_ready(self, server: FakeServer) -> None:
        """Arquivo da mesma versão e do mesmo hash dispensa novo download."""
        # Given
        use_case = UpdatesUseCase()
        release = _download(server, use_case)
        server.serve_manifest(release)

        # When
        status = use_case.check()

        # Then
        assert (status.state, status.release) == (UpdateState.READY, release)

    def test_newer_release_than_the_downloaded_is_offered(self, server: FakeServer) -> None:
        """Baixou a 6.10.0 e saiu a 6.11.0: a nova é oferecida, não a pronta."""
        # Given
        use_case = UpdatesUseCase()
        _download(server, use_case)
        newest = release_for(b'other-bytes' * 9, '6.11.0', ASSET_URL.replace('v6.10.0', 'v6.11.0'))
        server.serve_manifest(newest)

        # When
        status = use_case.check()

        # Then
        assert (status.state, status.release) == (UpdateState.AVAILABLE, newest)

    def test_same_version_with_other_hash_is_available(self, server: FakeServer) -> None:
        """Release republicada com outro conteúdo não reaproveita o arquivo antigo."""
        # Given
        use_case = UpdatesUseCase()
        _download(server, use_case)
        republished = release_for(b'republished' * 9)
        server.serve_manifest(republished)

        # When
        status = use_case.check()

        # Then
        assert (status.state, status.release) == (UpdateState.AVAILABLE, republished)

    @pytest.mark.parametrize('version', ['6.9.0', '6.8.9', '6.2.0'])
    def test_same_or_older_release_is_up_to_date_and_deletes_the_file(self, server: FakeServer, version: str) -> None:
        """Nada mais novo no servidor: o arquivo guardado é apagado."""
        # Given
        use_case = UpdatesUseCase()
        _download(server, use_case)
        current = release_for(_PAYLOAD, version)
        server.serve_manifest(current)

        # When
        status = use_case.check()

        # Then
        assert (status.state, status.release) == (UpdateState.UP_TO_DATE, current)
        assert use_case.repository.read_ready() is None
        assert not UpdatesDataSource()._zip.exists()

    def test_version_is_compared_by_number(self, server: FakeServer, monkeypatch: pytest.MonkeyPatch) -> None:
        """6.10.0 é mais nova que 6.9.0 (e não o contrário, como seria em texto)."""
        # Given
        server.serve_manifest(release_for(_PAYLOAD, '6.9.0'))
        monkeypatch.setattr(use_case_module, 'APP_INFO', fake_app_info('6.10.0'))

        # When
        status = UpdatesUseCase().check()

        # Then
        assert status.state is UpdateState.UP_TO_DATE


class TestUpdatesUseCaseLastCheck:
    def test_success_saves_the_moment(self, server: FakeServer, monkeypatch: pytest.MonkeyPatch) -> None:
        """Verificação que leu o manifesto grava o instante dela."""
        # Given
        instant = datetime(2026, 3, 5, 10, 20, tzinfo=timezone(timedelta(hours=-3)))
        monkeypatch.setattr(use_case_module, 'datetime', frozen_now(instant))
        server.serve_manifest(release_for(_PAYLOAD))
        use_case = UpdatesUseCase()

        # When
        use_case.check()

        # Then
        assert use_case.last_check() == instant

    @pytest.mark.parametrize('failure', [
        requests.ConnectionError('offline'),
        requests.Timeout('lento'),
    ])
    def test_failure_keeps_the_previous_moment(self, server: FakeServer, failure: Exception) -> None:
        """Se a consulta falha, a data anterior continua valendo."""
        # Given
        use_case = UpdatesUseCase()
        previous = datetime(2026, 1, 2, 3, 4, tzinfo=UTC)
        use_case.repository.save_last_check(previous)
        server.routes[MANIFEST_URL] = failure

        # When / Then
        with pytest.raises(type(failure)):
            use_case.check()
        assert use_case.last_check() == previous

    def test_invalid_manifest_keeps_the_previous_moment(self, server: FakeServer) -> None:
        """Manifesto recusado também não conta como verificação feita."""
        # Given
        use_case = UpdatesUseCase()
        previous = datetime(2026, 1, 2, 3, 4, tzinfo=UTC)
        use_case.repository.save_last_check(previous)
        bad = release_for(_PAYLOAD, url='https://evil.example/setup.zip')
        server.serve_manifest(bad)

        # When / Then
        with pytest.raises(UpdateError):
            use_case.check()
        assert use_case.last_check() == previous

    def test_never_checked_is_none(self, server: FakeServer) -> None:
        """Sem verificação anterior não há data."""
        # When
        moment = UpdatesUseCase().last_check()

        # Then
        assert moment is None
