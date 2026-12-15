"""Armazenamento do modo real: lê a pasta real e grava só por cima, em memória.

Cenários:
- a credencial, o cache e o índice vêm da pasta real, pelos mesmos storages do app;
- salvar, apagar e limpar tudo valem para o app e não alteram a pasta real, nem ela sem permissão de escrita;
- o índice gravado por um storage é visto pelos criados depois, sem tocar na pasta;
- o token da Meta da pasta nunca é lido, mas o gravado pelo app, na sessão, vale;
- o chaveiro fica desligado: nenhum segredo, curto ou longo, chega a ele, e a credencial vai para arquivo.
"""

import json
import os
import stat
import sys
from pathlib import Path

import keyring
import pytest

from maria_cacau.core.storage import (CacheStorage, SecurityStorage,
                                      StorageKey, StorageLocation)
from maria_cacau.core.storage._index import StorageIndex
from maria_cacau.core.storage._keychain import KeychainStorage
from tests.support.snapshot import snapshot
from tests.unit.tools.driver.conftest import GOOGLE_CREDENTIAL, META_TOKEN
from tools.driver import real_storage
from tools.driver.overlay import Overlay
from tools.driver.patching import Patches


@pytest.fixture
def installed(real_dir: Path, patches: Patches) -> Path:
    real_storage.install(patches, Overlay(real_dir, real_storage.HIDDEN_FILES))
    return real_dir


class TestRealStorageReads:
    def test_credential_cache_and_index_come_from_the_real_folder(self, installed: Path, tmp_path: Path):
        # When
        security, cache = SecurityStorage(), CacheStorage(tmp_path / "qualquer")

        # Then
        assert security.retrieve(StorageKey.GOOGLE_CREDENTIALS) == GOOGLE_CREDENTIAL
        assert cache.retrieve(StorageKey.SHEETS) == [{"nome": "Real", "sheet_id": "abc"}]
        assert cache.retrieve(StorageKey.ACTIVE_SHEET) == "abc"
        assert StorageIndex().get(StorageKey.GOOGLE_CREDENTIALS) is StorageLocation.FILE

    def test_corrupted_cache_reads_as_absent(self, installed: Path):
        # Given
        (installed / "sheets.json").write_text("{quebrado", encoding="utf-8")

        # When / Then
        assert CacheStorage(installed).retrieve(StorageKey.SHEETS) is None


class TestRealStorageWrites:
    def test_save_delete_and_clean_all_never_change_the_real_folder(self, installed: Path):
        # Given
        before = snapshot(installed)
        security, cache = SecurityStorage(), CacheStorage(installed)

        # When
        security.save("novo-certificado", StorageKey.GOOGLE_CREDENTIALS)
        cache.save([{"nome": "Outra", "sheet_id": "z"}], StorageKey.SHEETS)
        cache.delete(StorageKey.ACTIVE_SHEET)
        saved = (security.retrieve(StorageKey.GOOGLE_CREDENTIALS), cache.retrieve(StorageKey.SHEETS))
        removed = security.delete(StorageKey.GOOGLE_CREDENTIALS)
        security.clean_all()
        cache.clean_all()

        # Then
        assert saved == ("novo-certificado", [{"nome": "Outra", "sheet_id": "z"}])
        assert removed and security.retrieve(StorageKey.GOOGLE_CREDENTIALS) is None
        assert cache.retrieve(StorageKey.SHEETS) is None and cache.retrieve(StorageKey.ACTIVE_SHEET) is None
        assert snapshot(installed) == before

    def test_delete_tells_whether_the_credential_existed(self, installed: Path):
        # Given
        security = SecurityStorage()

        # When / Then
        assert security.delete(StorageKey.GOOGLE_CREDENTIALS) is True
        assert security.delete(StorageKey.GOOGLE_CREDENTIALS) is False

    def test_index_written_by_one_storage_is_seen_by_the_next_without_touching_the_folder(self, installed: Path):
        # Given
        before = snapshot(installed)
        SecurityStorage().save("curto", StorageKey.META_ACCESS_TOKEN)

        # When
        index = StorageIndex()

        # Then
        assert index.get(StorageKey.META_ACCESS_TOKEN) is StorageLocation.FILE
        assert snapshot(installed) == before

    @pytest.mark.skipif(sys.platform == "win32", reason="permissão de pasta só vale no POSIX")
    def test_works_with_a_real_folder_that_cannot_be_written(self, installed: Path):
        # Given
        before = snapshot(installed)
        os.chmod(installed, stat.S_IRUSR | stat.S_IXUSR)
        try:
            security = SecurityStorage()

            # When
            security.save("x", StorageKey.GOOGLE_CREDENTIALS)
            security.clean_all()

            # Then
            assert security.retrieve(StorageKey.GOOGLE_CREDENTIALS) is None
        finally:
            os.chmod(installed, stat.S_IRWXU)
        assert snapshot(installed) == before


class TestRealStorageMetaToken:
    def test_the_real_token_is_never_read(self, installed: Path):
        # Given
        security = SecurityStorage()

        # When / Then
        assert (installed / "meta-access-token.credential").read_text(encoding="utf-8") == META_TOKEN
        assert security.retrieve(StorageKey.META_ACCESS_TOKEN) is None

    def test_a_token_saved_in_the_session_is_readable_in_the_session(self, installed: Path):
        # Given
        security = SecurityStorage()

        # When
        security.save("da-sessao", StorageKey.META_ACCESS_TOKEN)

        # Then
        assert security.retrieve(StorageKey.META_ACCESS_TOKEN) == "da-sessao"


class TestRealStorageKeychain:
    def test_keychain_cannot_be_created(self, installed: Path):
        # When / Then
        with pytest.raises(OSError, match="chaveiro"):
            KeychainStorage()

    def test_secrets_never_reach_the_keychain(self, installed: Path, monkeypatch: pytest.MonkeyPatch):
        # Given
        def forbidden(*_args, **_kwargs):
            raise AssertionError("o chaveiro foi usado")

        for name in ("set_password", "get_password", "delete_password"):
            monkeypatch.setattr(keyring, name, forbidden)
        security = SecurityStorage()

        # When
        security.save("curto", StorageKey.META_ACCESS_TOKEN, StorageLocation.KEYCHAIN)
        security.save(json.dumps({"k": "v" * 2000}), StorageKey.GOOGLE_CREDENTIALS, StorageLocation.KEYCHAIN)

        # Then
        assert security.retrieve(StorageKey.META_ACCESS_TOKEN) == "curto"
        assert security.delete(StorageKey.META_ACCESS_TOKEN)
        assert security._keychain is None
