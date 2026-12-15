"""Recusa de gravar dado real num repositório git ou na pasta de dados reais.

Cenários:
- dentro de um repositório (pasta `.git`, ou arquivo `.git` de worktree), em qualquer profundidade e com destino
  ainda inexistente, é recusado dizendo qual é o repositório;
- dentro da pasta de dados reais, ou ela mesma, é recusado, inclusive por `..`;
- um atalho que aponta para dentro de um repositório ou da pasta real conta como dentro;
- fora de um repositório e da pasta real passa.
"""

import sys
from pathlib import Path

import pytest

from tools.driver import output_guard
from tools.driver.protocol import DriverError


@pytest.fixture
def real_dir(tmp_path: Path) -> Path:
    folder = tmp_path / "real"
    folder.mkdir()
    return folder


class TestOutputGuardRepository:
    def test_inside_a_repository_is_refused(self, tmp_path: Path, real_dir: Path):
        # Given
        (tmp_path / "repo" / ".git").mkdir(parents=True)
        (tmp_path / "repo" / "a" / "b").mkdir(parents=True)

        # When / Then
        for target in (tmp_path / "repo" / "x.png", tmp_path / "repo" / "a" / "b" / "ainda-nao-existe.json"):
            with pytest.raises(DriverError, match="repositório git"):
                output_guard.refuse_output(target, real_dir)
        assert output_guard.enclosing_repository(tmp_path / "repo" / "a" / "x.png") == (tmp_path / "repo").resolve()

    def test_a_worktree_marker_file_counts_as_a_repository(self, tmp_path: Path, real_dir: Path):
        # Given
        (tmp_path / "wt").mkdir()
        (tmp_path / "wt" / ".git").write_text("gitdir: /algum/lugar", encoding="utf-8")

        # When / Then
        with pytest.raises(DriverError):
            output_guard.refuse_output(tmp_path / "wt" / "x.png", real_dir)

    @pytest.mark.skipif(sys.platform == "win32", reason="atalho exige privilégio no Windows")
    def test_a_symlink_into_a_repository_counts_as_inside(self, tmp_path: Path, real_dir: Path):
        # Given
        (tmp_path / "repo" / ".git").mkdir(parents=True)
        (tmp_path / "fora").mkdir()
        (tmp_path / "fora" / "atalho").symlink_to(tmp_path / "repo", target_is_directory=True)

        # When / Then
        with pytest.raises(DriverError):
            output_guard.refuse_output(tmp_path / "fora" / "atalho" / "x.png", real_dir)


class TestOutputGuardRealFolder:
    def test_the_real_folder_and_anything_inside_it_is_refused(self, tmp_path: Path, real_dir: Path):
        # When / Then
        for target in (real_dir, real_dir / "sheets.json", real_dir / "novo" / "x.png", tmp_path / "outra" / ".." / "real" / "x"):
            with pytest.raises(DriverError, match="pasta de dados reais"):
                output_guard.refuse_output(target, real_dir)

    @pytest.mark.skipif(sys.platform == "win32", reason="atalho exige privilégio no Windows")
    def test_a_symlink_into_the_real_folder_counts_as_inside(self, tmp_path: Path, real_dir: Path):
        # Given
        (tmp_path / "atalho").symlink_to(real_dir, target_is_directory=True)

        # When / Then
        with pytest.raises(DriverError, match="pasta de dados reais"):
            output_guard.refuse_output(tmp_path / "atalho" / "x.png", real_dir)

    def test_a_sibling_with_the_same_prefix_is_not_the_real_folder(self, tmp_path: Path, real_dir: Path):
        # When / Then
        output_guard.refuse_output(tmp_path / "real-outra" / "x.png", real_dir)


class TestOutputGuardOutside:
    def test_outside_any_repository_and_the_real_folder_passes(self, tmp_path: Path, real_dir: Path):
        # When / Then
        output_guard.refuse_output(tmp_path / "x.png", real_dir)
