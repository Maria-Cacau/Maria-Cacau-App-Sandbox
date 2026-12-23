"""`UpdatesRepository`: o que vale do manifesto e do arquivo guardado, e a data da última verificação.

Cenários:
- manifesto: aceita só asset das releases oficiais, sha256 de 64 hex (maiúsculo vira minúsculo),
  tamanho inteiro positivo (nem zero, nem negativo, nem booleano), versão `N(.N)*`; erro HTTP sobe;
- `read_ready`: com metadados que não servem (ausentes, quebrados ou recusados pelo mesmo crivo do
  manifesto) não há arquivo pronto;
- `prepare_installer`: reconfere o hash antes de extrair (arquivo trocado no disco nunca chega a
  `setup.exe`) e devolve o `setup.exe` extraído;
- `download` e `clear` repassam ao data source;
- última verificação: grava e lê o instante com o fuso; valor corrompido vira nulo.

Fora deste arquivo: o download em si, a extração e o disco (data source), abrir o instalador
(installer), a decisão de oferecer a versão (use case) e os eventos de log.
"""

import json
from datetime import UTC, datetime, timedelta, timezone

import pytest
import requests

from maria_cacau.features.updates.data import data_source as data_source_module
from maria_cacau.features.updates.data import repository as repository_module
from maria_cacau.features.updates.data.data_source import UpdatesDataSource
from maria_cacau.features.updates.data.repository import UpdatesRepository
from maria_cacau.features.updates.domain.errors import (
    UpdateError,
    UpdateVerificationError,
)
from maria_cacau.features.updates.domain.models import ReleaseModel
from tests.mocks.updates import (
    ASSET_URL,
    MANIFEST_URL,
    FakeResponse,
    FakeServer,
    release_for,
    zip_of,
)
from tests.support.signing import signed

_PAYLOAD = b'0123456789' * 20
_SHA = 'ab' * 32


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> FakeServer:
    fake = FakeServer()
    monkeypatch.setattr(data_source_module.requests, 'get', fake.get)
    return fake


@pytest.fixture
def repo() -> UpdatesRepository:
    return UpdatesRepository()


@pytest.fixture
def files() -> UpdatesDataSource:
    return UpdatesDataSource()


def _download_zip(repo: UpdatesRepository, server: FakeServer, members: dict[str, bytes]) -> ReleaseModel:
    payload = zip_of(members)
    release = release_for(payload)
    server.serve_file(release, [payload])
    repo.download(release, lambda _r: None, lambda: False)
    return release


def _manifest(**overrides: object) -> dict:
    data = {'version': '6.10.0', 'url': ASSET_URL, 'sha256': _SHA, 'size': 100}
    data.update(overrides)
    return data


class TestUpdatesRepositoryFetchLatest:
    def test_valid_manifest_becomes_a_release(self, repo: UpdatesRepository, server: FakeServer) -> None:
        """Manifesto completo vira o release, com o hash em minúsculas."""
        # Given
        server.routes[MANIFEST_URL] = FakeResponse(json_body=signed(_manifest(sha256='AB' * 32)))

        # When
        release = repo.fetch_latest()

        # Then
        assert release == ReleaseModel('6.10.0', ASSET_URL, _SHA, 100)

    @pytest.mark.parametrize('url', [
        'https://evil.example/Maria-Cacau/Maria-Cacau-App/releases/download/v6.10.0/setup.zip',
        'http://github.com/Maria-Cacau/Maria-Cacau-App/releases/download/v6.10.0/setup.zip',
        'https://github.com/Maria-Cacau/Maria-Cacau-App/releases/latest/download/setup.zip',
        'https://github.com/Maria-Cacau/Maria-Cacau-App/releases/downloadx/v6.10.0/setup.zip',
        'https://github.com/Maria-Cacau/Other-App/releases/download/v6.10.0/setup.zip',
        'https://github.com.evil.example/Maria-Cacau/Maria-Cacau-App/releases/download/v1/setup.zip',
        'https://evil.example/?u=https://github.com/Maria-Cacau/Maria-Cacau-App/releases/download/x',
        'https://evil.example/https://github.com/Maria-Cacau/Maria-Cacau-App/releases/download/v6.10.0/setup.zip',
        ' https://github.com/Maria-Cacau/Maria-Cacau-App/releases/download/v6.10.0/setup.zip',
        '',
    ])
    def test_asset_outside_the_official_releases_is_refused(
        self, repo: UpdatesRepository, server: FakeServer, url: str
    ) -> None:
        """O endereço do arquivo só pode ser de um asset das releases oficiais."""
        # Given
        server.routes[MANIFEST_URL] = FakeResponse(json_body=signed(_manifest(url=url)))

        # When / Then
        with pytest.raises(UpdateError):
            repo.fetch_latest()

    @pytest.mark.parametrize('sha', ['', 'a' * 63, 'a' * 65, 'ab' * 31, 'ab' * 33, 'zz' * 32, ('ab' * 32) + '\n', ' ' + 'ab' * 31 + 'a'])
    def test_sha256_must_be_sixty_four_hex_digits(
        self, repo: UpdatesRepository, server: FakeServer, sha: str
    ) -> None:
        """Hash curto, longo, com letra fora de hex ou com sobra é recusado."""
        # Given
        server.routes[MANIFEST_URL] = FakeResponse(json_body=signed(_manifest(sha256=sha)))

        # When / Then
        with pytest.raises(UpdateError):
            repo.fetch_latest()

    @pytest.mark.parametrize('size', [0, -1, -4096, True, False, 12.5, '100', None])
    def test_size_must_be_a_positive_integer(
        self, repo: UpdatesRepository, server: FakeServer, size: object
    ) -> None:
        """Tamanho zero, negativo, booleano, decimal ou texto é recusado."""
        # Given
        server.routes[MANIFEST_URL] = FakeResponse(json_body=signed(_manifest(size=size)))

        # When / Then
        with pytest.raises(UpdateError):
            repo.fetch_latest()

    def test_size_one_is_accepted(self, repo: UpdatesRepository, server: FakeServer) -> None:
        """O menor tamanho positivo passa."""
        # Given
        server.routes[MANIFEST_URL] = FakeResponse(json_body=signed(_manifest(size=1)))

        # When
        release = repo.fetch_latest()

        # Then
        assert release.size == 1

    @pytest.mark.parametrize('version', ['v6.10.0', '6.10.0-beta', '', 'latest'])
    def test_invalid_version_is_refused(self, repo: UpdatesRepository, server: FakeServer, version: str) -> None:
        """Versão fora de `N(.N)*` não entra."""
        # Given
        server.routes[MANIFEST_URL] = FakeResponse(json_body=signed(_manifest(version=version)))

        # When / Then
        with pytest.raises(UpdateError):
            repo.fetch_latest()

    @pytest.mark.parametrize('field', ['version', 'url', 'sha256', 'size'])
    def test_missing_field_is_refused(self, repo: UpdatesRepository, server: FakeServer, field: str) -> None:
        """Faltando qualquer campo o manifesto é recusado."""
        # Given
        body = _manifest()
        del body[field]
        server.routes[MANIFEST_URL] = FakeResponse(json_body=signed(body))

        # When / Then
        with pytest.raises(UpdateError):
            repo.fetch_latest()

    @pytest.mark.parametrize('body', [[], 'texto', None, 7])
    def test_manifest_that_is_not_an_object_is_refused(
        self, repo: UpdatesRepository, server: FakeServer, body: object
    ) -> None:
        """JSON que não é objeto não é manifesto."""
        # Given
        server.routes[MANIFEST_URL] = FakeResponse(json_body=body)

        # When / Then
        with pytest.raises(UpdateError):
            repo.fetch_latest()

    def test_manifest_without_a_valid_signature_is_refused(self, repo: UpdatesRepository, server: FakeServer) -> None:
        """Manifesto correto em tudo, mas sem assinatura, não vira release."""
        # Given
        server.routes[MANIFEST_URL] = FakeResponse(json_body=_manifest())

        # When / Then
        with pytest.raises(UpdateVerificationError):
            repo.fetch_latest()

    def test_http_error_propagates(self, repo: UpdatesRepository, server: FakeServer) -> None:
        """Resposta 404 ou 500 não vira release."""
        # Given
        server.routes[MANIFEST_URL] = FakeResponse(json_body=signed(_manifest()), status=404)

        # When / Then
        with pytest.raises(requests.HTTPError):
            repo.fetch_latest()


class TestUpdatesRepositoryReadReady:
    @pytest.mark.parametrize('meta', [
        None,
        '',
        '{quebrado',
        '[]',
        json.dumps({'version': '6.10.0'}),
        json.dumps(_manifest(url='https://evil.example/setup.zip')),
        json.dumps(_manifest(sha256='nope')),
        json.dumps(_manifest(size=0)),
    ])
    def test_zip_with_missing_or_refused_metadata_is_none(self, repo: UpdatesRepository, files: UpdatesDataSource, meta: str | None) -> None:
        """Metadados ausentes, ilegíveis ou recusados pelo mesmo crivo do manifesto."""
        # Given
        files._dir.mkdir(parents=True, exist_ok=True)
        files._zip.write_bytes(_PAYLOAD)
        if meta is not None:
            files._meta.write_text(meta, encoding='utf-8')

        # When
        ready = repo.read_ready()

        # Then
        assert ready is None


class TestUpdatesRepositoryPrepareInstaller:
    def test_returns_the_extracted_setup(self, repo: UpdatesRepository, server: FakeServer,
                                         files: UpdatesDataSource) -> None:
        """Arquivo íntegro: extrai e devolve o `setup.exe` da pasta de atualização."""
        # Given
        release = _download_zip(repo, server, {'Instalador-6.10.0.exe': b'MZ-real'})

        # When
        path = repo.prepare_installer(release)

        # Then
        assert path == files._dir / 'setup.exe'
        assert path.read_bytes() == b'MZ-real'

    def test_file_changed_on_disk_is_refused_before_extracting(
        self, repo: UpdatesRepository, server: FakeServer, files: UpdatesDataSource
    ) -> None:
        """Um zip válido, mas diferente do baixado, é recusado e nada é extraído."""
        # Given
        release = _download_zip(repo, server, {'setup.exe': b'MZ-real'})
        files._zip.write_bytes(zip_of({'setup.exe': b'MZ-tampered'}))

        # When / Then
        with pytest.raises(UpdateVerificationError):
            repo.prepare_installer(release)
        assert not files._setup.exists()

    def test_expected_hash_comes_from_the_release_given(self, repo: UpdatesRepository, server: FakeServer,
                                                        files: UpdatesDataSource) -> None:
        """O hash esperado é o do release recebido, não o do arquivo em disco."""
        # Given
        release = _download_zip(repo, server, {'setup.exe': b'MZ-real'})
        other = ReleaseModel(release.version, release.url, _SHA, release.size)

        # When / Then
        with pytest.raises(UpdateVerificationError):
            repo.prepare_installer(other)
        assert not files._setup.exists()

    def test_missing_file_is_refused(self, repo: UpdatesRepository) -> None:
        """Sem arquivo não há o que instalar."""
        # When / Then
        with pytest.raises(UpdateVerificationError):
            repo.prepare_installer(release_for(_PAYLOAD))


class TestUpdatesRepositoryDownloadAndClear:
    def test_download_is_read_back_as_ready(self, repo: UpdatesRepository, server: FakeServer) -> None:
        """O que o download deixa no disco vale como arquivo pronto, com a mesma release."""
        # Given
        release = release_for(_PAYLOAD)
        server.serve_file(release, [_PAYLOAD])
        seen: list[int] = []

        # When
        repo.download(release, seen.append, lambda: False)

        # Then
        assert seen == [200]
        assert repo.read_ready() == release

    def test_failed_download_leaves_nothing_ready(self, repo: UpdatesRepository, server: FakeServer) -> None:
        """Download recusado não deixa arquivo pronto."""
        # Given
        release = release_for(_PAYLOAD)
        server.serve_file(release, [b'x' * len(_PAYLOAD)])

        # When / Then
        with pytest.raises(UpdateVerificationError):
            repo.download(release, lambda _r: None, lambda: False)
        assert repo.read_ready() is None

    def test_clear_removes_the_ready_file(self, repo: UpdatesRepository, server: FakeServer) -> None:
        """Depois de limpar, não há arquivo pronto."""
        # Given
        release = release_for(_PAYLOAD)
        server.serve_file(release, [_PAYLOAD])
        repo.download(release, lambda _r: None, lambda: False)

        # When
        repo.clear()

        # Then
        assert repo.read_ready() is None


class TestUpdatesRepositoryLastCheck:
    def test_saved_moment_is_read_back(self, repo: UpdatesRepository) -> None:
        """O instante gravado volta igual, com fuso."""
        # Given
        moment = datetime(2026, 3, 5, 10, 20, 30, tzinfo=UTC)

        # When
        repo.save_last_check(moment)

        # Then
        read = UpdatesRepository().last_check()
        assert read == moment
        assert read.utcoffset() == timedelta(0)

    def test_offset_of_the_saved_moment_is_kept(self, repo: UpdatesRepository) -> None:
        """O fuso gravado volta como estava, não como o da máquina."""
        # Given
        moment = datetime(2026, 3, 5, 10, 20, tzinfo=timezone(timedelta(hours=-3)))

        # When
        repo.save_last_check(moment)

        # Then
        assert repo.last_check().utcoffset() == timedelta(hours=-3)

    def test_a_newer_save_replaces_the_older(self, repo: UpdatesRepository) -> None:
        """Gravar de novo troca o valor."""
        # Given
        repo.save_last_check(datetime(2026, 3, 5, tzinfo=UTC))

        # When
        repo.save_last_check(datetime(2026, 4, 6, tzinfo=UTC))

        # Then
        assert repo.last_check() == datetime(2026, 4, 6, tzinfo=UTC)

    def test_never_saved_is_none(self, repo: UpdatesRepository) -> None:
        """Sem gravação não há data."""
        # When
        moment = repo.last_check()

        # Then
        assert moment is None

    def test_corrupt_value_is_none(self, repo: UpdatesRepository) -> None:
        """Texto que não é data vira nulo, não erro."""
        # Given
        repo._cache.save('ontem à tarde', repository_module._CHECK_KEY)

        # When
        moment = repo.last_check()

        # Then
        assert moment is None
