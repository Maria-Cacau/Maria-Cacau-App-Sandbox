"""`SecurityStorage`: decide entre cofre e arquivo e mantém o índice.

Cenários:
- destino ao salvar: até 1024 caracteres vai ao cofre, acima vai ao arquivo (conta caracteres, não
  bytes); quem pede arquivo recebe arquivo; quem pede cofre com dado grande recebe arquivo; o
  segredo existe em um destino só e o índice diz qual;
- mudou de destino (dado cresceu ou encolheu): o registro antigo é removido e a leitura devolve o novo;
- sem cofre disponível: tudo vai ao arquivo e volta de lá;
- ler: índice ausente ou corrompido acha o dado nos dois destinos e se corrige; índice apontando para
  o destino errado também; sem o dado em lugar nenhum, nulo;
- apagar: com índice remove do destino e do índice; sem índice remove de onde estiver; nada a apagar
  devolve falso;
- índice aponta para o cofre mas o cofre está indisponível: ler, salvar, apagar e limpar usam o arquivo;
- apagar com índice defasado ou perdido não deixa uma cópia que a leitura ache depois;
- limpar tudo: remove do cofre as chaves do índice, os arquivos e o índice.

Fora deste arquivo: cada backend sozinho e o formato do índice (arquivos próprios).
"""

import pytest

from maria_cacau.core.environment import DATA_DIR
from maria_cacau.core.storage import SecurityStorage, StorageLocation
from maria_cacau.core.storage import _security as security_module
from maria_cacau.core.storage._index import StorageIndex
from maria_cacau.testing import memory_keyring

KEY = "segredo-um"
OTHER = "segredo-dois"
_SERVICE = "maria-cacau"
_LIMIT = 1024


def _in_keychain(key: str) -> str | None:
    return memory_keyring.get_password(_SERVICE, key)


def _in_file(key: str) -> str | None:
    path = DATA_DIR / f"{key}.credential"
    return path.read_text(encoding="utf-8") if path.exists() else None


def _where(key: str) -> list[StorageLocation]:
    found = []
    if _in_keychain(key) is not None:
        found.append(StorageLocation.KEYCHAIN)
    if _in_file(key) is not None:
        found.append(StorageLocation.FILE)
    return found


def _indexed(key: str) -> StorageLocation | None:
    return StorageIndex().get(key)


class TestSecurityStorageSave:
    @pytest.mark.parametrize(("data", "preferred", "expected"), [
        ("x", None, StorageLocation.KEYCHAIN),
        ("x" * _LIMIT, None, StorageLocation.KEYCHAIN),
        ("x" * (_LIMIT + 1), None, StorageLocation.FILE),
        ("ç" * _LIMIT, None, StorageLocation.KEYCHAIN),
        ("ç" * (_LIMIT + 1), None, StorageLocation.FILE),
        ("x", StorageLocation.FILE, StorageLocation.FILE),
        ("x" * _LIMIT, StorageLocation.FILE, StorageLocation.FILE),
        ("x", StorageLocation.KEYCHAIN, StorageLocation.KEYCHAIN),
        ("x" * _LIMIT, StorageLocation.KEYCHAIN, StorageLocation.KEYCHAIN),
        ("x" * (_LIMIT + 1), StorageLocation.KEYCHAIN, StorageLocation.FILE),
        ("x" * (_LIMIT + 1), StorageLocation.FILE, StorageLocation.FILE),
    ])
    def test_secret_goes_to_one_place_and_the_index_says_where(
        self, data: str, preferred: StorageLocation | None, expected: StorageLocation,
    ) -> None:
        """Tamanho e preferência decidem o destino; o dado existe só nele."""
        # Given
        storage = SecurityStorage()

        # When
        storage.save(data, KEY, preferred)

        # Then
        assert _where(KEY) == [expected]
        assert _indexed(KEY) is expected
        assert storage.retrieve(KEY) == data

    @pytest.mark.parametrize(("first", "second", "expected"), [
        ("x" * 10, "y" * (_LIMIT + 1), StorageLocation.FILE),
        ("x" * (_LIMIT + 1), "y" * 10, StorageLocation.KEYCHAIN),
    ])
    def test_moving_between_places_removes_the_old_record(
        self, first: str, second: str, expected: StorageLocation,
    ) -> None:
        """Mudou de destino: o antigo é apagado e a leitura devolve a versão nova."""
        # Given
        storage = SecurityStorage()
        storage.save(first, KEY)

        # When
        storage.save(second, KEY)

        # Then
        assert _where(KEY) == [expected]
        assert _indexed(KEY) is expected
        assert storage.retrieve(KEY) == second

    def test_saving_again_in_the_same_place_overwrites(self) -> None:
        """Mesmo destino: o valor novo substitui o antigo."""
        # Given
        storage = SecurityStorage()
        storage.save("antigo", KEY)

        # When
        storage.save("novo", KEY)

        # Then
        assert storage.retrieve(KEY) == "novo"
        assert _where(KEY) == [StorageLocation.KEYCHAIN]

    def test_keys_do_not_mix(self) -> None:
        """Cada chave guarda o próprio segredo."""
        # Given
        storage = SecurityStorage()

        # When
        storage.save("um", KEY)
        storage.save("dois", OTHER, StorageLocation.FILE)

        # Then
        assert (storage.retrieve(KEY), storage.retrieve(OTHER)) == ("um", "dois")


class TestSecurityStorageWithoutKeychain:
    @pytest.fixture(autouse=True)
    def keychain_unavailable(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def fail() -> None:
            raise RuntimeError("sem cofre")
        monkeypatch.setattr(security_module, "KeychainStorage", fail)

    @pytest.mark.parametrize("preferred", [None, StorageLocation.KEYCHAIN, StorageLocation.FILE])
    def test_everything_goes_to_the_file(self, preferred: StorageLocation | None) -> None:
        """Sem cofre, qualquer pedido cai no arquivo e a leitura vem de lá."""
        # Given
        storage = SecurityStorage()

        # When
        storage.save("segredo", KEY, preferred)

        # Then
        assert _where(KEY) == [StorageLocation.FILE]
        assert _indexed(KEY) is StorageLocation.FILE
        assert storage.retrieve(KEY) == "segredo"

    def test_delete_and_clean_all_work_on_files(self) -> None:
        """Apagar e limpar funcionam só com o arquivo."""
        # Given
        storage = SecurityStorage()
        storage.save("a", KEY)
        storage.save("b", OTHER)

        # When
        deleted = storage.delete(KEY)
        storage.clean_all()

        # Then
        assert deleted is True
        assert _where(KEY) == [] and _where(OTHER) == []


class TestSecurityStorageIndexedKeychainUnavailable:
    @pytest.fixture(autouse=True)
    def keychain_unavailable(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def fail() -> None:
            raise RuntimeError("sem cofre")
        monkeypatch.setattr(security_module, "KeychainStorage", fail)
        StorageIndex().set(KEY, StorageLocation.KEYCHAIN)

    def test_retrieve_reads_the_file(self) -> None:
        """Índice no cofre mas cofre fora: o dado vem do arquivo."""
        # Given
        (DATA_DIR / f"{KEY}.credential").write_text("no-arquivo", encoding="utf-8")

        # When / Then
        assert SecurityStorage().retrieve(KEY) == "no-arquivo"

    def test_retrieve_without_secret_reads_none(self) -> None:
        """Sem dado em lugar nenhum, nulo, sem levantar."""
        # When / Then
        assert SecurityStorage().retrieve(KEY) is None

    def test_save_goes_to_the_file_and_the_index_follows(self) -> None:
        """Salvar cai no arquivo, o índice passa a dizer arquivo e a leitura devolve o valor novo."""
        # Given
        storage = SecurityStorage()

        # When
        storage.save("novo", KEY, StorageLocation.KEYCHAIN)

        # Then
        assert _in_file(KEY) == "novo"
        assert _indexed(KEY) is StorageLocation.FILE
        assert storage.retrieve(KEY) == "novo"

    def test_delete_removes_the_file(self) -> None:
        """Apagar remove o arquivo e o índice, e informa que apagou."""
        # Given
        (DATA_DIR / f"{KEY}.credential").write_text("no-arquivo", encoding="utf-8")
        storage = SecurityStorage()

        # When
        deleted = storage.delete(KEY)

        # Then
        assert deleted is True
        assert _in_file(KEY) is None
        assert _indexed(KEY) is None

    def test_clean_all_clears_files_and_index_without_raising(self) -> None:
        """Limpar tudo com o cofre fora apaga arquivos e índice."""
        # Given
        (DATA_DIR / f"{KEY}.credential").write_text("no-arquivo", encoding="utf-8")
        SecurityStorage().save("outro", OTHER, StorageLocation.FILE)

        # When
        SecurityStorage().clean_all()

        # Then
        assert _in_file(KEY) is None and _in_file(OTHER) is None
        assert StorageIndex().items() == []


class TestSecurityStorageRetrieve:
    def test_unknown_key_reads_none(self) -> None:
        """Dado em lugar nenhum lê nulo."""
        # When / Then
        assert SecurityStorage().retrieve("nada") is None

    @pytest.mark.parametrize("corrupted", [b"{nao e json", b"", b"\xff\xfe\x00\x80"])
    def test_corrupted_index_still_finds_the_secret_and_heals(self, corrupted: bytes) -> None:
        """Índice ilegível não impede a leitura nos dois destinos, e é refeito."""
        # Given
        SecurityStorage().save("no-cofre", KEY)
        SecurityStorage().save("no-arquivo", OTHER, StorageLocation.FILE)
        (DATA_DIR / "storage-index").write_bytes(corrupted)
        storage = SecurityStorage()

        # When
        found = (storage.retrieve(KEY), storage.retrieve(OTHER))

        # Then
        assert found == ("no-cofre", "no-arquivo")
        assert _indexed(KEY) is StorageLocation.KEYCHAIN
        assert _indexed(OTHER) is StorageLocation.FILE

    def test_missing_index_still_finds_the_secret_in_the_keychain(self) -> None:
        """Sem índice o cofre é consultado."""
        # Given
        memory_keyring.set_password(_SERVICE, KEY, "no-cofre")

        # When / Then
        assert SecurityStorage().retrieve(KEY) == "no-cofre"
        assert _indexed(KEY) is StorageLocation.KEYCHAIN

    def test_missing_index_still_finds_the_secret_in_the_file(self) -> None:
        """Sem índice a pasta também é consultada."""
        # Given
        (DATA_DIR / f"{KEY}.credential").write_text("no-arquivo", encoding="utf-8")

        # When / Then
        assert SecurityStorage().retrieve(KEY) == "no-arquivo"
        assert _indexed(KEY) is StorageLocation.FILE

    @pytest.mark.parametrize(("stale", "actual"), [
        (StorageLocation.KEYCHAIN, StorageLocation.FILE),
        (StorageLocation.FILE, StorageLocation.KEYCHAIN),
    ])
    def test_index_pointing_to_the_wrong_place_is_corrected(
        self, stale: StorageLocation, actual: StorageLocation,
    ) -> None:
        """Índice que aponta para onde o dado não está: acha no outro e corrige."""
        # Given
        if actual is StorageLocation.FILE:
            (DATA_DIR / f"{KEY}.credential").write_text("segredo", encoding="utf-8")
        else:
            memory_keyring.set_password(_SERVICE, KEY, "segredo")
        StorageIndex().set(KEY, stale)

        # When
        value = SecurityStorage().retrieve(KEY)

        # Then
        assert value == "segredo"
        assert _indexed(KEY) is actual


class TestSecurityStorageDelete:
    @pytest.mark.parametrize("preferred", [StorageLocation.KEYCHAIN, StorageLocation.FILE])
    def test_delete_with_index_removes_the_secret_and_the_index(
        self, preferred: StorageLocation,
    ) -> None:
        """Apagar tira o dado do destino e do índice; só aquela chave."""
        # Given
        storage = SecurityStorage()
        storage.save("a", KEY, preferred)
        storage.save("b", OTHER)

        # When
        deleted = storage.delete(KEY)

        # Then
        assert deleted is True
        assert _where(KEY) == []
        assert _indexed(KEY) is None
        assert storage.retrieve(OTHER) == "b"

    def test_delete_twice_reports_nothing_the_second_time(self) -> None:
        """Depois de apagado, apagar de novo devolve falso."""
        # Given
        storage = SecurityStorage()
        storage.save("a", KEY)
        storage.delete(KEY)

        # When / Then
        assert storage.delete(KEY) is False

    @pytest.mark.parametrize("where", [StorageLocation.KEYCHAIN, StorageLocation.FILE])
    def test_delete_without_index_finds_the_secret(self, where: StorageLocation) -> None:
        """Sem índice o dado é apagado de onde estiver."""
        # Given
        if where is StorageLocation.FILE:
            (DATA_DIR / f"{KEY}.credential").write_text("v", encoding="utf-8")
        else:
            memory_keyring.set_password(_SERVICE, KEY, "v")

        # When
        deleted = SecurityStorage().delete(KEY)

        # Then
        assert deleted is True
        assert _where(KEY) == []

    @pytest.mark.parametrize("indexed", [StorageLocation.KEYCHAIN, StorageLocation.FILE])
    def test_delete_with_index_but_no_secret_reports_nothing_deleted(
        self, indexed: StorageLocation,
    ) -> None:
        """Índice sem dado correspondente: nada foi apagado, e a entrada do índice sai."""
        # Given
        StorageIndex().set(KEY, indexed)

        # When
        deleted = SecurityStorage().delete(KEY)

        # Then
        assert deleted is False
        assert _indexed(KEY) is None

    def test_delete_with_stale_index_leaves_no_copy_behind(self) -> None:
        """Índice aponta o cofre mas o segredo está no arquivo: depois de apagar, nada pode ser lido."""
        # Given
        (DATA_DIR / f"{KEY}.credential").write_text("no-arquivo", encoding="utf-8")
        StorageIndex().set(KEY, StorageLocation.KEYCHAIN)
        storage = SecurityStorage()

        # When
        storage.delete(KEY)

        # Then
        assert storage.retrieve(KEY) is None

    def test_delete_with_lost_index_leaves_no_copy_behind(self) -> None:
        """Índice perdido e o segredo nos dois lugares: depois de apagar, nada pode ser lido."""
        # Given
        memory_keyring.set_password(_SERVICE, KEY, "no-cofre")
        (DATA_DIR / f"{KEY}.credential").write_text("no-arquivo", encoding="utf-8")
        storage = SecurityStorage()

        # When
        storage.delete(KEY)

        # Then
        assert storage.retrieve(KEY) is None

    def test_delete_unknown_key(self) -> None:
        """Chave que não existe devolve falso."""
        # When / Then
        assert SecurityStorage().delete("nada") is False


class TestSecurityStorageCleanAll:
    def test_removes_keychain_keys_of_the_index_files_and_the_index(self) -> None:
        """Limpar tira os segredos dos dois destinos e esvazia o índice."""
        # Given
        storage = SecurityStorage()
        storage.save("a", KEY)
        storage.save("b", OTHER, StorageLocation.FILE)

        # When
        storage.clean_all()

        # Then
        assert _where(KEY) == [] and _where(OTHER) == []
        assert StorageIndex().items() == []
        assert storage.retrieve(KEY) is None
