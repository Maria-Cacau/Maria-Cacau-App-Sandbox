"""Recusa gravar dado real onde ele poderia vazar ou sobrescrever a origem: dentro de um repositório git ou da
própria pasta de dados reais."""

from pathlib import Path

from .protocol import DriverError


def enclosing_repository(path: Path) -> Path | None:
    """Raiz do repositório git que contém o caminho (existente ou não), ou `None`."""
    start = path.resolve()
    for folder in (start, *start.parents):
        if (folder / ".git").exists():
            return folder
    return None


def refuse_output(path: Path, real_dir: Path) -> None:
    """Levanta `DriverError` se gravar em `path` cairia num repositório git ou dentro de `real_dir`."""
    target = path.resolve()
    if target == real_dir.resolve() or real_dir.resolve() in target.parents:
        raise DriverError(f"Com dados reais não grave dentro da pasta de dados reais ({real_dir}). Use uma pasta fora dela.")
    repository = enclosing_repository(path)
    if repository is not None:
        raise DriverError(f"Com dados reais não grave dentro de um repositório git ({repository}). Use uma pasta fora dele, como a do sistema para temporários.")
