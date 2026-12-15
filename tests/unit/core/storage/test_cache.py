"""`CacheStorage`: cache em arquivos JSON de uma pasta.

Cenários:
- a pasta é criada, com os pais, se não existir;
- salvar e ler devolve o mesmo valor, inclusive os que parecem vazios (texto vazio, lista vazia, zero,
  falso), que não se confundem com "nada salvo"; acentos sobrevivem;
- chave nunca salva lê nulo; arquivo corrompido (texto solto, vazio, bytes que não são UTF-8) também;
- salvar de novo sobrescreve; chaves diferentes não se misturam;
- apagar devolve verdadeiro se existia e falso se não, e a chave passa a ler nulo;
- limpar tudo remove só os `.json`, e o arquivo do índice do storage seguro (mesma pasta) sobrevive.

Fora deste arquivo: quem usa o cache e as chaves.
"""

from pathlib import Path

import pytest

from maria_cacau.core.environment import DATA_DIR
from maria_cacau.core.storage import CacheStorage, StorageLocation
from maria_cacau.core.storage._index import StorageIndex


class TestCacheStorageRoot:
    def test_creates_the_folder_with_its_parents(self, tmp_path: Path) -> None:
        """Pasta inexistente é criada na construção."""
        # Given
        root = tmp_path / "a" / "b"

        # When
        CacheStorage(root)

        # Then
        assert root.is_dir()


class TestCacheStorageSaveRetrieve:
    @pytest.mark.parametrize("value", [
        {"nome": "Pedidos ç", "n": [1, 2]}, [{"a": 1}], "texto", "", [], 0, False, 1.5,
    ])
    def test_roundtrip_returns_what_was_saved(self, tmp_path: Path, value: object) -> None:
        """O valor lido é o salvo, mesmo quando parece vazio."""
        # Given
        cache = CacheStorage(tmp_path)

        # When
        cache.save(value, "chave")

        # Then
        assert cache.retrieve("chave") == value
        assert type(cache.retrieve("chave")) is type(value)

    def test_unknown_key_reads_none(self, tmp_path: Path) -> None:
        """Chave nunca salva não existe."""
        # When / Then
        assert CacheStorage(tmp_path).retrieve("nada") is None

    @pytest.mark.parametrize("content", [b"{nao e json", b"", b"\xff\xfe\x00\x80"])
    def test_corrupted_file_reads_as_empty(self, tmp_path: Path, content: bytes) -> None:
        """Arquivo ilegível vira nulo, sem levantar."""
        # Given
        cache = CacheStorage(tmp_path)
        (tmp_path / "chave.json").write_bytes(content)

        # When / Then
        assert cache.retrieve("chave") is None

    def test_saving_again_overwrites(self, tmp_path: Path) -> None:
        """A segunda gravação da mesma chave substitui a primeira."""
        # Given
        cache = CacheStorage(tmp_path)
        cache.save("primeiro", "chave")

        # When
        cache.save("segundo", "chave")

        # Then
        assert cache.retrieve("chave") == "segundo"

    def test_keys_do_not_mix(self, tmp_path: Path) -> None:
        """Cada chave tem o próprio valor."""
        # Given
        cache = CacheStorage(tmp_path)

        # When
        cache.save("a", "k1")
        cache.save("b", "k2")

        # Then
        assert (cache.retrieve("k1"), cache.retrieve("k2")) == ("a", "b")


class TestCacheStorageDelete:
    def test_delete_existing_key(self, tmp_path: Path) -> None:
        """Apagar o que existe devolve verdadeiro e a chave passa a ler nulo."""
        # Given
        cache = CacheStorage(tmp_path)
        cache.save("x", "chave")

        # When
        deleted = cache.delete("chave")

        # Then
        assert deleted is True
        assert cache.retrieve("chave") is None

    def test_delete_missing_key(self, tmp_path: Path) -> None:
        """Apagar o que não existe devolve falso."""
        # When / Then
        assert CacheStorage(tmp_path).delete("nada") is False


class TestCacheStorageCleanAll:
    def test_removes_only_json_files(self, tmp_path: Path) -> None:
        """Limpar tira os `.json` e deixa o resto da pasta."""
        # Given
        cache = CacheStorage(tmp_path)
        cache.save("a", "k1")
        cache.save("b", "k2")
        (tmp_path / "segredo.credential").write_text("x", encoding="utf-8")
        (tmp_path / "storage-index").write_text("{}", encoding="utf-8")

        # When
        cache.clean_all()

        # Then
        assert sorted(path.name for path in tmp_path.iterdir()) == ["segredo.credential", "storage-index"]

    def test_keeps_the_secure_storage_index_in_the_data_folder(self) -> None:
        """Limpar o cache da pasta de dados não apaga o índice dos segredos."""
        # Given
        cache = CacheStorage(DATA_DIR)
        cache.save("a", "k1")
        StorageIndex().set("segredo", StorageLocation.FILE)

        # When
        cache.clean_all()

        # Then
        assert cache.retrieve("k1") is None
        assert StorageIndex().items() == [("segredo", StorageLocation.FILE)]
