"""`UpdatesDataSource`: manifesto na rede e arquivo baixado em disco.

Cenários:
- manifesto: entregue como veio, com limite de espera; erro HTTP sobe;
- download: hash ou tamanho errado (a menos, a mais) nunca deixa o zip nem o `.part`; cancelar apaga o
  `.part`; uma exceção de fora do esperado também; sucesso grava zip e metadados; progresso entregue em
  bytes acumulados; um download novo apaga o anterior; o arquivo vem em fluxo e com limite de espera;
- `read_metadata`: sem zip ou com metadados que não são JSON não há o que devolver;
- `verify`: reconfere o hash do arquivo em disco, e recusa arquivo ausente;
- `extract_installer`: zip com um `.exe` grava `setup.exe`; zero ou mais de um é recusado; o nome do
  membro (`../`, caminho absoluto) não decide o destino; zip corrompido é recusado;
- `clear`: apaga tudo e tolera a ausência.

Fora deste arquivo: validar o manifesto e a data da última verificação (repository), abrir o
instalador (installer) e os eventos de log.
"""

import io
import json
import zipfile
from pathlib import Path

import pytest
import requests

from maria_cacau.features.updates.data import data_source as data_source_module
from maria_cacau.features.updates.data.data_source import UpdatesDataSource
from maria_cacau.features.updates.domain.errors import (
    UpdateCancelledError,
    UpdateVerificationError,
)
from maria_cacau.features.updates.domain.models import ReleaseModel
from tests.mocks.updates import (
    ASSET_URL,
    MANIFEST_URL,
    FakeResponse,
    FakeServer,
    manifest_of,
    release_for,
)

_PAYLOAD = b'0123456789' * 20
_SHA = 'ab' * 32


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> FakeServer:
    fake = FakeServer()
    monkeypatch.setattr(data_source_module.requests, 'get', fake.get)
    return fake


@pytest.fixture
def source() -> UpdatesDataSource:
    return UpdatesDataSource()


def _zip_of(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def _install_zip(source: UpdatesDataSource, server: FakeServer, members: dict[str, bytes]) -> ReleaseModel:
    payload = _zip_of(members)
    release = release_for(payload)
    server.serve_file(release, [payload])
    source.download(release, lambda _r: None, lambda: False)
    return release


def _manifest(**overrides: object) -> dict:
    data = {'version': '6.10.0', 'url': ASSET_URL, 'sha256': _SHA, 'size': 100}
    data.update(overrides)
    return data


class TestUpdatesDataSourceFetchManifest:
    def test_returns_the_json_without_judging_it(self, source: UpdatesDataSource, server: FakeServer) -> None:
        """Entrega o que a rede trouxe, mesmo malformado: quem valida é o repository."""
        # Given
        server.routes[MANIFEST_URL] = FakeResponse(json_body={'version': 3, 'url': 'x'})

        # When
        raw = source.fetch_manifest()

        # Then
        assert raw == {'version': 3, 'url': 'x'}

    def test_manifest_request_has_a_timeout(self, source: UpdatesDataSource, server: FakeServer) -> None:
        """A consulta ao manifesto nunca fica pendurada: conexão 10 s, leitura 15 s."""
        # Given
        server.routes[MANIFEST_URL] = FakeResponse(json_body=_manifest())

        # When
        source.fetch_manifest()

        # Then
        assert server.kwargs == [{'timeout': (10, 15)}]

    def test_http_error_propagates(self, source: UpdatesDataSource, server: FakeServer) -> None:
        """Resposta 404 ou 500 não vira release."""
        # Given
        server.routes[MANIFEST_URL] = FakeResponse(json_body=_manifest(), status=404)

        # When / Then
        with pytest.raises(requests.HTTPError):
            source.fetch_manifest()




class TestUpdatesDataSourceDownload:
    def test_success_saves_the_zip_and_the_metadata(self, source: UpdatesDataSource, server: FakeServer) -> None:
        """Baixado e conferido: zip no lugar, sem `.part`, e o arquivo vale como pronto."""
        # Given
        release = release_for(_PAYLOAD)
        server.serve_file(release, [_PAYLOAD[:70], _PAYLOAD[70:]])

        # When
        source.download(release, lambda _r: None, lambda: False)

        # Then
        assert source._zip.read_bytes() == _PAYLOAD
        assert not source._part.exists()
        assert source.read_metadata() == manifest_of(release)
        assert json.loads(source._meta.read_text(encoding='utf-8')) == manifest_of(release)

    def test_request_streams_with_a_timeout(self, source: UpdatesDataSource, server: FakeServer) -> None:
        """O arquivo vem em fluxo, sem carregar tudo na memória, e com limite de espera."""
        # Given
        release = release_for(_PAYLOAD)
        server.serve_file(release, [_PAYLOAD])

        # When
        source.download(release, lambda _r: None, lambda: False)

        # Then
        assert server.urls == [release.url]
        assert server.kwargs == [{'stream': True, 'timeout': (10, 30)}]

    def test_progress_reports_accumulated_bytes(self, source: UpdatesDataSource, server: FakeServer) -> None:
        """Cada pedaço informa o total recebido até ali."""
        # Given
        release = release_for(_PAYLOAD)
        server.serve_file(release, [_PAYLOAD[:50], _PAYLOAD[50:120], _PAYLOAD[120:]])
        seen: list[int] = []

        # When
        source.download(release, seen.append, lambda: False)

        # Then
        assert seen == [50, 120, 200]

    def test_wrong_hash_leaves_nothing_behind(self, source: UpdatesDataSource, server: FakeServer) -> None:
        """Mesmo tamanho, outro conteúdo: recusado, sem zip e sem `.part`."""
        # Given
        release = release_for(_PAYLOAD)
        server.serve_file(release, [b'x' * len(_PAYLOAD)])

        # When / Then
        with pytest.raises(UpdateVerificationError, match='hash'):
            source.download(release, lambda _r: None, lambda: False)
        assert not source._zip.exists()
        assert not source._part.exists()
        assert source.read_metadata() is None

    @pytest.mark.parametrize('delta', [-1, -100])
    def test_fewer_bytes_than_promised_leaves_nothing_behind(
        self, source: UpdatesDataSource, server: FakeServer, delta: int
    ) -> None:
        """Arquivo incompleto é recusado, sem zip e sem `.part`."""
        # Given
        release = release_for(_PAYLOAD)
        server.serve_file(release, [_PAYLOAD[:len(_PAYLOAD) + delta]])

        # When / Then
        with pytest.raises(UpdateVerificationError, match='incompleto'):
            source.download(release, lambda _r: None, lambda: False)
        assert not source._zip.exists()
        assert not source._part.exists()

    @pytest.mark.parametrize('extra', [1, 100])
    def test_more_bytes_than_promised_leaves_nothing_behind(
        self, source: UpdatesDataSource, server: FakeServer, extra: int
    ) -> None:
        """Arquivo maior que o prometido é interrompido e não deixa nada."""
        # Given
        release = release_for(_PAYLOAD)
        server.serve_file(release, [_PAYLOAD, b'x' * extra])

        # When / Then
        with pytest.raises(UpdateVerificationError, match='maior'):
            source.download(release, lambda _r: None, lambda: False)
        assert not source._zip.exists()
        assert not source._part.exists()

    def test_cancel_deletes_the_part_file(self, source: UpdatesDataSource, server: FakeServer) -> None:
        """Cancelar no meio apaga o `.part` e não deixa zip."""
        # Given
        release = release_for(_PAYLOAD)
        server.serve_file(release, [_PAYLOAD[:100], _PAYLOAD[100:]])
        answers = iter([False, True])

        # When / Then
        with pytest.raises(UpdateCancelledError):
            source.download(release, lambda _r: None, lambda: next(answers))
        assert not source._part.exists()
        assert not source._zip.exists()

    def test_unexpected_error_deletes_the_part_file(self, source: UpdatesDataSource, server: FakeServer) -> None:
        """Erro que o fluxo não trata também apaga o `.part`."""
        # Given
        release = release_for(_PAYLOAD)
        server.serve_file(release, [_PAYLOAD[:100], _PAYLOAD[100:]])

        def explode(_received: int) -> None:
            raise KeyboardInterrupt

        # When / Then
        with pytest.raises(KeyboardInterrupt):
            source.download(release, explode, lambda: False)
        assert not source._part.exists()

    def test_http_error_leaves_nothing(self, source: UpdatesDataSource, server: FakeServer) -> None:
        """Resposta de erro não deixa arquivo."""
        # Given
        release = release_for(_PAYLOAD)
        server.serve_file(release, [], status=500)

        # When / Then
        with pytest.raises(requests.HTTPError):
            source.download(release, lambda _r: None, lambda: False)
        assert not source._part.exists()
        assert source.read_metadata() is None

    def test_a_failed_download_deletes_the_previous_file(self, source: UpdatesDataSource, server: FakeServer) -> None:
        """Começar outro download descarta o arquivo pronto anterior: ele não fica de pé se o novo falha."""
        # Given
        old = _install_zip(source, server, {'setup.exe': b'old'})
        new = release_for(_PAYLOAD, '6.11.0', ASSET_URL.replace('v6.10.0', 'v6.11.0'))
        server.serve_file(new, [b'x' * len(_PAYLOAD)])

        # When / Then
        with pytest.raises(UpdateVerificationError):
            source.download(new, lambda _r: None, lambda: False)
        assert old.version == '6.10.0'
        assert source.read_metadata() is None



class TestUpdatesDataSourceReadMetadata:
    def test_without_zip_is_none(self, source: UpdatesDataSource) -> None:
        """Só os metadados, sem o zip, não é arquivo pronto."""
        # Given
        source._dir.mkdir(parents=True, exist_ok=True)
        source._meta.write_text(json.dumps(_manifest()), encoding='utf-8')

        # When
        metadata = source.read_metadata()

        # Then
        assert metadata is None

    def test_returns_what_was_saved_without_judging_it(self, source: UpdatesDataSource) -> None:
        """Com o zip, devolve o JSON gravado como está, mesmo que seja inválido como release."""
        # Given
        source._dir.mkdir(parents=True, exist_ok=True)
        source._zip.write_bytes(_PAYLOAD)
        source._meta.write_text(json.dumps(_manifest(sha256='nope')), encoding='utf-8')

        # When
        metadata = source.read_metadata()

        # Then
        assert metadata == _manifest(sha256='nope')

    @pytest.mark.parametrize('meta', [None, '', '{quebrado'])
    def test_zip_with_missing_or_unreadable_metadata_is_none(self, source: UpdatesDataSource, meta: str | None) -> None:
        """Metadados ausentes ou que não são JSON: nada a devolver."""
        # Given
        source._dir.mkdir(parents=True, exist_ok=True)
        source._zip.write_bytes(_PAYLOAD)
        if meta is not None:
            source._meta.write_text(meta, encoding='utf-8')

        # When
        metadata = source.read_metadata()

        # Then
        assert metadata is None


class TestUpdatesDataSourceVerify:
    def test_intact_file_passes(self, source: UpdatesDataSource, server: FakeServer) -> None:
        """Arquivo igual ao do hash prometido passa."""
        # Given
        payload = _zip_of({'setup.exe': b'a'})
        release = _install_zip(source, server, {'setup.exe': b'a'})

        # When / Then
        source.verify(release)
        assert source._zip.read_bytes() == payload

    def test_file_changed_after_download_is_refused(self, source: UpdatesDataSource, server: FakeServer) -> None:
        """Um byte trocado em disco depois do download reprova na conferência."""
        # Given
        release = _install_zip(source, server, {'setup.exe': b'a'})
        content = bytearray(source._zip.read_bytes())
        content[-1] ^= 0xFF
        source._zip.write_bytes(bytes(content))

        # When / Then
        with pytest.raises(UpdateVerificationError):
            source.verify(release)

    def test_other_release_hash_is_refused(self, source: UpdatesDataSource, server: FakeServer) -> None:
        """O hash esperado vem do release recebido, não do arquivo."""
        # Given
        release = _install_zip(source, server, {'setup.exe': b'a'})
        other = ReleaseModel(release.version, release.url, _SHA, release.size)

        # When / Then
        with pytest.raises(UpdateVerificationError):
            source.verify(other)

    def test_missing_file_is_refused(self, source: UpdatesDataSource) -> None:
        """Sem arquivo não há o que instalar."""
        # When / Then
        with pytest.raises(UpdateVerificationError):
            source.verify(release_for(_PAYLOAD))



class TestUpdatesDataSourceExtractInstaller:
    def test_single_exe_is_written_as_setup_exe(self, source: UpdatesDataSource, server: FakeServer) -> None:
        """O único `.exe` do zip vira `setup.exe`, mesmo com outros arquivos ao lado."""
        # Given
        _install_zip(source, server, {'Instalador-6.10.0.EXE': b'MZ-real', 'LEIAME.txt': b'oi'})

        # When
        path = source.extract_installer()

        # Then
        assert path == source._dir / 'setup.exe'
        assert path.read_bytes() == b'MZ-real'

    @pytest.mark.parametrize('members', [
        {'LEIAME.txt': b'oi'},
        {},
        {'a.exe': b'1', 'b.exe': b'2'},
        {'a.exe': b'1', 'sub/b.exe': b'2', 'LEIAME.txt': b'oi'},
        {'pasta.exe/': b''},
    ])
    def test_zero_or_many_executables_are_refused(
        self, source: UpdatesDataSource, server: FakeServer, members: dict[str, bytes]
    ) -> None:
        """Só um instalador por zip: nenhum ou vários são recusados e nada é extraído."""
        # Given
        _install_zip(source, server, members)

        # When / Then
        with pytest.raises(UpdateVerificationError):
            source.extract_installer()
        assert not source._setup.exists()

    def test_directory_entry_named_like_an_exe_is_ignored(self, source: UpdatesDataSource, server: FakeServer) -> None:
        """Pasta `x.exe/` no zip não conta como instalador."""
        # Given
        _install_zip(source, server, {'pasta.exe/': b'', 'Setup.exe': b'MZ-real'})

        # When
        path = source.extract_installer()

        # Then
        assert path.read_bytes() == b'MZ-real'

    @pytest.mark.parametrize('name', ['../evil.exe', '/tmp/evil.exe', 'a/../../evil.exe', 'C:\\evil.exe'])
    def test_member_name_never_decides_the_destination(
        self, source: UpdatesDataSource, server: FakeServer, tmp_path: Path, name: str
    ) -> None:
        """Nome com `..` ou caminho absoluto é gravado do mesmo jeito em `setup.exe`."""
        # Given
        _install_zip(source, server, {name: b'MZ'})

        # When
        path = source.extract_installer()

        # Then
        assert path == source._dir / 'setup.exe'
        assert path.read_bytes() == b'MZ'
        assert sorted(p.name for p in source._dir.parent.iterdir() if p.name.endswith('evil.exe')) == []

    def test_corrupt_zip_is_refused(self, source: UpdatesDataSource) -> None:
        """Arquivo que não é zip vira erro de verificação."""
        # Given
        source._dir.mkdir(parents=True, exist_ok=True)
        source._zip.write_bytes(b'isto nao e um zip')

        # When / Then
        with pytest.raises(UpdateVerificationError):
            source.extract_installer()

    def test_missing_zip_is_refused(self, source: UpdatesDataSource) -> None:
        """Sem o zip também vira erro de verificação, não de sistema."""
        # When / Then
        with pytest.raises(UpdateVerificationError):
            source.extract_installer()



class TestUpdatesDataSourceClear:
    def test_removes_everything_and_tolerates_absence(self, source: UpdatesDataSource, server: FakeServer) -> None:
        """Apaga zip, metadados e instalador; sem pasta nenhuma, não falha."""
        # Given
        _install_zip(source, server, {'setup.exe': b'MZ'})
        source.extract_installer()

        # When
        source.clear()
        source.clear()

        # Then
        assert not source._dir.exists()
