"""Camada de escrita por cima de uma pasta só de leitura.

Cenários:
- a leitura cai na pasta quando a camada não tem o arquivo, e a escrita por cima vale sem tocar na pasta;
- remover esconde o arquivo da pasta e diz se ele existia; gravar de novo o traz de volta;
- um nome escondido nunca é lido da pasta, mas vale depois de gravado por cima;
- a listagem por sufixo mistura pasta e camada, sem o removido nem o escondido;
- pasta ausente vale como vazia e nome com caminho é recusado;
- nenhuma operação altera a pasta (nomes, conteúdo e datas), nem com ela sem permissão de escrita.
"""

import os
import stat
import sys
from pathlib import Path

import pytest

from tests.support.snapshot import snapshot
from tools.driver.overlay import Overlay


@pytest.fixture
def base(tmp_path: Path) -> Path:
    folder = tmp_path / "real"
    folder.mkdir()
    (folder / "a.credential").write_text("segredo-a", encoding="utf-8")
    (folder / "b.credential").write_text("segredo-b", encoding="utf-8")
    (folder / "c.json").write_text('{"c": 1}', encoding="utf-8")
    (folder / "hidden.credential").write_text("nunca", encoding="utf-8")
    return folder


class TestOverlay:
    def test_read_falls_through_to_the_folder_and_a_write_shadows_it(self, base: Path):
        # Given
        overlay, before = Overlay(base), snapshot(base)

        # When
        initial = overlay.read("a.credential")
        overlay.write("a.credential", "novo")

        # Then
        assert initial == "segredo-a" and overlay.read("a.credential") == "novo"
        assert snapshot(base) == before

    def test_delete_hides_the_file_and_tells_whether_it_existed(self, base: Path):
        # Given
        overlay, before = Overlay(base), snapshot(base)

        # When
        existed, missing = overlay.delete("a.credential"), overlay.delete("nao-existe.credential")

        # Then
        assert existed and not missing
        assert overlay.read("a.credential") is None and not overlay.exists("a.credential")
        assert snapshot(base) == before

    def test_write_after_delete_brings_the_file_back(self, base: Path):
        # Given
        overlay = Overlay(base)
        overlay.delete("a.credential")

        # When
        overlay.write("a.credential", "de volta")

        # Then
        assert overlay.read("a.credential") == "de volta" and overlay.exists("a.credential")

    def test_hidden_name_is_never_read_from_the_folder(self, base: Path):
        # Given
        overlay = Overlay(base, hidden=["hidden.credential"])

        # When / Then
        assert overlay.read("hidden.credential") is None and not overlay.exists("hidden.credential")
        assert not overlay.delete("hidden.credential")
        overlay.write("hidden.credential", "por cima")
        assert overlay.read("hidden.credential") == "por cima"
        assert (base / "hidden.credential").read_text(encoding="utf-8") == "nunca"

    def test_names_mix_folder_and_layer_without_deleted_or_hidden(self, base: Path):
        # Given
        overlay = Overlay(base, hidden=["hidden.credential"])
        overlay.write("novo.credential", "x")
        overlay.delete("b.credential")

        # When / Then
        assert overlay.names(".credential") == ["a.credential", "novo.credential"]
        assert overlay.names(".json") == ["c.json"]
        overlay.write("hidden.credential", "por cima")
        assert "hidden.credential" in overlay.names(".credential")

    def test_missing_folder_is_empty(self, tmp_path: Path):
        # Given
        overlay = Overlay(tmp_path / "nao-existe")

        # When / Then
        assert overlay.read("a.credential") is None and not overlay.exists("a.credential")
        assert overlay.names(".credential") == []

    @pytest.mark.parametrize("name", ["", "../fora", "sub/arquivo", "..", "a/../b"])
    def test_names_with_a_path_are_refused(self, base: Path, name: str):
        # Given
        overlay = Overlay(base)

        # When / Then
        for operation in (overlay.read, overlay.exists, overlay.delete, lambda n: overlay.write(n, "x")):
            with pytest.raises(ValueError):
                operation(name)

    @pytest.mark.skipif(sys.platform == "win32", reason="permissão de pasta só vale no POSIX")
    def test_works_with_a_folder_that_cannot_be_written(self, base: Path):
        # Given
        before = snapshot(base)
        os.chmod(base, stat.S_IRUSR | stat.S_IXUSR)
        try:
            overlay = Overlay(base)

            # When
            overlay.write("a.credential", "x")
            overlay.delete("b.credential")
            overlay.write("novo.credential", "y")

            # Then
            assert overlay.read("novo.credential") == "y" and overlay.read("b.credential") is None
        finally:
            os.chmod(base, stat.S_IRWXU)
        assert snapshot(base) == before
