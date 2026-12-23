"""`StorageKey`: os nomes das chaves são o formato já gravado na máquina de quem atualiza o app.

Cenários:
- cada chave tem o texto literal esperado, e nenhuma chave nova entra sem passar por aqui;
- dado de cofre gravado à mão sob o nome literal (cofre com índice, arquivo com índice, arquivo sem
  índice) é lido pelo `SecurityStorage` por meio da chave do enum;
- dado de cache gravado à mão em `<nome>.json` é lido pelo `CacheStorage` por meio da chave do enum;
- um consumidor real (`AuthRepository`) envia ao backend a credencial da Meta gravada à mão.

Fora deste arquivo: o comportamento de cada storage (arquivos próprios).
"""

import json

import pytest

from maria_cacau.core.environment import DATA_DIR
from maria_cacau.core.storage import CacheStorage, SecurityStorage, StorageKey
from maria_cacau.features.auth.data import AuthRepository
from maria_cacau.testing import memory_keyring
from tests.mocks.settings import install_backend

_SERVICE = "maria-cacau"

SECURITY_KEYS = [
    (StorageKey.GOOGLE_CREDENTIALS, "google-credentials"),
    (StorageKey.META_ACCESS_TOKEN, "meta-access-token"),
]

CACHE_KEYS = [
    (StorageKey.GOOGLE_CREDENTIALS_FILE, "google-credentials-file"),
    (StorageKey.SHEETS, "sheets"),
    (StorageKey.META_SETTINGS, "meta-settings"),
    (StorageKey.ACTIVE_SHEET, "active-sheet"),
]


def _write_index(entries: dict[str, str]) -> None:
    (DATA_DIR / "storage-index").write_text(json.dumps(entries), encoding="utf-8")


def _write_credential_file(name: str, value: str) -> None:
    (DATA_DIR / f"{name}.credential").write_text(value, encoding="utf-8")


def _fresh_security() -> SecurityStorage:
    return SecurityStorage()


class TestStorageKeyNames:
    @pytest.mark.parametrize(("key", "literal"), SECURITY_KEYS + CACHE_KEYS)
    def test_key_keeps_its_literal_text(self, key: StorageKey, literal: str) -> None:
        """Renomear o valor faria o app atualizado não achar o que o anterior gravou."""
        # When / Then
        assert key.value == literal

    def test_no_key_is_left_without_a_literal_check(self) -> None:
        """Chave nova precisa entrar na lista de textos literais deste arquivo."""
        # Given
        checked = {key for key, _ in SECURITY_KEYS + CACHE_KEYS}

        # When / Then
        assert checked == set(StorageKey)


class TestStorageKeyLegacySecurity:
    @pytest.mark.parametrize(("key", "literal"), SECURITY_KEYS)
    def test_reads_legacy_keychain_entry_with_index(self, key: StorageKey, literal: str) -> None:
        """Segredo no cofre sob o nome literal e índice apontando para o cofre."""
        # Given
        memory_keyring.set_password(_SERVICE, literal, "valor-antigo")
        _write_index({literal: "keychain"})

        # When
        value = _fresh_security().retrieve(key)

        # Then
        assert value == "valor-antigo"

    @pytest.mark.parametrize(("key", "literal"), SECURITY_KEYS)
    def test_reads_legacy_file_entry_with_index(self, key: StorageKey, literal: str) -> None:
        """Segredo em `<nome>.credential` e índice apontando para o arquivo."""
        # Given
        _write_credential_file(literal, "valor-antigo")
        _write_index({literal: "file"})

        # When
        value = _fresh_security().retrieve(key)

        # Then
        assert value == "valor-antigo"

    @pytest.mark.parametrize(("key", "literal"), SECURITY_KEYS)
    def test_reads_legacy_file_entry_without_index(self, key: StorageKey, literal: str) -> None:
        """Sem índice, a busca nos dois destinos acha o arquivo gravado sob o nome literal."""
        # Given
        _write_credential_file(literal, "valor-antigo")

        # When
        value = _fresh_security().retrieve(key)

        # Then
        assert value == "valor-antigo"

    @pytest.mark.parametrize(("key", "literal"), SECURITY_KEYS)
    def test_saving_writes_under_the_literal_name(self, key: StorageKey, literal: str) -> None:
        """O que o app grava hoje é o que a próxima versão vai procurar pelo nome literal."""
        # Given
        storage = _fresh_security()

        # When
        storage.save("valor-novo", key)

        # Then
        assert memory_keyring.get_password(_SERVICE, literal) == "valor-novo"
        assert json.loads((DATA_DIR / "storage-index").read_text(encoding="utf-8")) == {literal: "keychain"}


class TestStorageKeyLegacyCache:
    @pytest.mark.parametrize(("key", "literal"), CACHE_KEYS)
    def test_reads_legacy_json_file(self, key: StorageKey, literal: str) -> None:
        """Cache em `<nome>.json` gravado antes da atualização é lido pela chave do enum."""
        # Given
        (DATA_DIR / f"{literal}.json").write_text(json.dumps({"antigo": 1}), encoding="utf-8")

        # When
        value = CacheStorage(DATA_DIR).retrieve(key)

        # Then
        assert value == {"antigo": 1}

    @pytest.mark.parametrize(("key", "literal"), CACHE_KEYS)
    def test_saving_writes_under_the_literal_name(self, key: StorageKey, literal: str) -> None:
        """O arquivo gravado hoje leva o nome literal da chave."""
        # When
        CacheStorage(DATA_DIR).save({"novo": 1}, key)

        # Then
        assert json.loads((DATA_DIR / f"{literal}.json").read_text(encoding="utf-8")) == {"novo": 1}


class TestStorageKeyLegacyConsumer:
    def test_meta_credentials_written_by_the_previous_version_reach_the_backend(self) -> None:
        """Token no cofre e ajustes em `meta-settings.json`, ambos com o nome literal, bastam."""
        # Given
        memory_keyring.set_password(_SERVICE, "meta-access-token", "token-antigo")
        _write_index({"meta-access-token": "keychain"})
        settings = {"dataset_id": "123", "test_event_code": "TEST1"}
        (DATA_DIR / "meta-settings.json").write_text(json.dumps(settings), encoding="utf-8")
        backend = install_backend()

        # When
        AuthRepository().connect_meta()

        # Then
        assert [r.body for r in backend.requests] == [{"access_token": "token-antigo", "settings": settings}]
