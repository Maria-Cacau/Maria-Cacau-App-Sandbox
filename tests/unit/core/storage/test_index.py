"""`StorageIndex`: índice chave → destino, guardado em arquivo.

Cenários:
- arquivo ausente ou corrompido (texto solto, vazio, bytes que não são UTF-8): começa vazio;
- arquivo que é JSON válido mas não um objeto, ou com destino desconhecido: também começa utilizável;
- gravar, trocar e apagar chave persistem, e outra instância sobre o mesmo arquivo enxerga;
- limpar esvazia e persiste; a pasta do arquivo é criada na primeira gravação.

Fora deste arquivo: o uso do índice para achar o segredo (SecurityStorage).
"""

from pathlib import Path

import pytest

from maria_cacau.core.storage import StorageLocation
from maria_cacau.core.storage._index import StorageIndex


class TestStorageIndexLoad:
    def test_missing_file_starts_empty(self, tmp_path: Path) -> None:
        """Sem arquivo não há chave."""
        # When
        index = StorageIndex(tmp_path / "storage-index")

        # Then
        assert index.items() == []
        assert index.get("k") is None

    @pytest.mark.parametrize("content", [b"{nao e json", b"", b"\xff\xfe\x00\x80"])
    def test_corrupted_file_starts_empty(self, tmp_path: Path, content: bytes) -> None:
        """Arquivo ilegível vira índice vazio, sem levantar."""
        # Given
        path = tmp_path / "storage-index"
        path.write_bytes(content)

        # When
        index = StorageIndex(path)

        # Then
        assert index.items() == []

    @pytest.mark.parametrize("content", ["[]", "null", "5", '"texto"'])
    def test_valid_json_that_is_not_an_object_starts_empty(self, tmp_path: Path, content: str) -> None:
        """O índice é só dica: arquivo fora do formato não pode travar o app."""
        # Given
        path = tmp_path / "storage-index"
        path.write_text(content, encoding="utf-8")

        # When
        index = StorageIndex(path)

        # Then
        try:
            assert index.get("k") is None
        finally:
            index._data = {}
            path.write_text("{}", encoding="utf-8")

    def test_unknown_location_is_ignored(self, tmp_path: Path) -> None:
        """Destino que não existe mais no app não pode travar a leitura da chave."""
        # Given
        path = tmp_path / "storage-index"
        path.write_text('{"k": "nuvem"}', encoding="utf-8")

        # When / Then
        assert StorageIndex(path).get("k") is None


class TestStorageIndexWrite:
    def test_set_is_visible_to_another_instance(self, tmp_path: Path) -> None:
        """Gravar persiste: outra instância sobre o mesmo arquivo lê o destino."""
        # Given
        path = tmp_path / "pasta" / "storage-index"
        StorageIndex(path).set("k1", StorageLocation.KEYCHAIN)
        StorageIndex(path).set("k2", StorageLocation.FILE)

        # When
        other = StorageIndex(path)

        # Then
        assert other.get("k1") is StorageLocation.KEYCHAIN
        assert other.get("k2") is StorageLocation.FILE
        assert other.items() == [("k1", StorageLocation.KEYCHAIN), ("k2", StorageLocation.FILE)]

    def test_set_again_replaces_the_location(self, tmp_path: Path) -> None:
        """A segunda gravação da chave troca o destino."""
        # Given
        path = tmp_path / "storage-index"
        index = StorageIndex(path)
        index.set("k", StorageLocation.KEYCHAIN)

        # When
        index.set("k", StorageLocation.FILE)

        # Then
        assert StorageIndex(path).get("k") is StorageLocation.FILE

    def test_delete_removes_only_that_key_and_persists(self, tmp_path: Path) -> None:
        """Apagar uma chave deixa as outras, e persiste; apagar chave ausente não levanta."""
        # Given
        path = tmp_path / "storage-index"
        index = StorageIndex(path)
        index.set("k1", StorageLocation.KEYCHAIN)
        index.set("k2", StorageLocation.FILE)

        # When
        index.delete("k1")
        index.delete("nada")

        # Then
        assert StorageIndex(path).items() == [("k2", StorageLocation.FILE)]

    def test_clear_empties_and_persists(self, tmp_path: Path) -> None:
        """Limpar esvazia o índice e o arquivo."""
        # Given
        path = tmp_path / "storage-index"
        index = StorageIndex(path)
        index.set("k1", StorageLocation.KEYCHAIN)

        # When
        index.clear()

        # Then
        assert index.items() == []
        assert StorageIndex(path).items() == []
