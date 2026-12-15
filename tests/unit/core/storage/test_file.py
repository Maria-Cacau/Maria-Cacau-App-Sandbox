"""`FileStorage`: segredos em arquivos `.credential` da pasta de dados.

Cenários:
- salvar e ler devolve o mesmo texto, com acentos; chave nunca salva lê nulo;
- o nome do arquivo troca `/` e `\\` da chave, então a chave não sai da pasta;
- no sistema com permissões, o arquivo fica só do dono;
- apagar devolve verdadeiro se existia e falso se não;
- limpar tudo remove só os `.credential`.

Fora deste arquivo: a escolha entre cofre e arquivo (SecurityStorage).
"""

import stat
import sys

import pytest

from maria_cacau.core.environment import DATA_DIR
from maria_cacau.core.storage._file import FileStorage


class TestFileStorageSaveRetrieve:
    def test_roundtrip(self) -> None:
        """O texto lido é o salvo."""
        # Given
        storage = FileStorage()

        # When
        storage.save("segredo ç", "chave")

        # Then
        assert storage.retrieve("chave") == "segredo ç"

    def test_unknown_key_reads_none(self) -> None:
        """Chave nunca salva lê nulo."""
        # When / Then
        assert FileStorage().retrieve("nada") is None

    @pytest.mark.parametrize("key", ["a/b", "a\\b"])
    def test_separators_in_the_key_stay_inside_the_folder(self, key: str) -> None:
        """Barras viram `_` e o arquivo fica direto na pasta de dados."""
        # Given
        storage = FileStorage()

        # When
        storage.save("v", key)

        # Then
        assert (DATA_DIR / "a_b.credential").read_text(encoding="utf-8") == "v"
        assert storage.retrieve(key) == "v"

    @pytest.mark.skipif(sys.platform == "win32", reason="Windows não tem permissão de arquivo por dono")
    def test_file_is_owner_only(self) -> None:
        """Só o dono lê e escreve o arquivo do segredo."""
        # When
        FileStorage().save("v", "chave")

        # Then
        assert stat.S_IMODE((DATA_DIR / "chave.credential").stat().st_mode) == 0o600


class TestFileStorageDelete:
    def test_delete_existing_key(self) -> None:
        """Apagar o que existe devolve verdadeiro e a chave passa a ler nulo."""
        # Given
        storage = FileStorage()
        storage.save("v", "chave")

        # When
        deleted = storage.delete("chave")

        # Then
        assert deleted is True
        assert storage.retrieve("chave") is None

    def test_delete_missing_key(self) -> None:
        """Apagar o que não existe devolve falso."""
        # When / Then
        assert FileStorage().delete("nada") is False


class TestFileStorageCleanAll:
    def test_removes_only_credential_files(self) -> None:
        """Limpar tira os `.credential` e deixa o resto da pasta."""
        # Given
        storage = FileStorage()
        storage.save("a", "k1")
        storage.save("b", "k2")
        (DATA_DIR / "cache.json").write_text("1", encoding="utf-8")

        # When
        storage.clean_all()

        # Then
        assert sorted(path.name for path in DATA_DIR.iterdir() if path.name != "logs.log") == ["cache.json"]
