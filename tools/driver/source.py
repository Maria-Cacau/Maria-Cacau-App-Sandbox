"""Versão do app de outra pasta (um worktree do repositório) rodando com o driver desta."""

import importlib
import sys
from pathlib import Path

from .protocol import DriverError

NEEDED = (
    ("maria_cacau.app", "AppCoordinator"),
    ("maria_cacau.app.window", "MainWindow"),
    ("maria_cacau.backend._server", "_app"),
    ("maria_cacau.core.bus", "bus"),
    ("maria_cacau.core.network", "HTTPRequest"),
    ("maria_cacau.core.network", "HTTPResponse"),
    ("maria_cacau.core.network", "override"),
    ("maria_cacau.core.network._config", "get_client"),
    ("maria_cacau.core.environment", "DATA_DIR"),
    ("maria_cacau.testing", "seed_meta_credentials"),
)
_SIGNALS = ("request_started", "request_finished", "app_init_finished")


def resolve(folder: str) -> Path:
    """A pasta do app a usar, que precisa ter o pacote `maria_cacau`."""
    path = Path(folder).resolve()
    if not (path / "maria_cacau" / "__init__.py").is_file():
        raise DriverError(f"A pasta {folder} não tem o pacote maria_cacau. Use a raiz de um worktree do repositório.")
    return path


def use(path: Path) -> None:
    """Faz o `maria_cacau` ser o de `path`; antes de qualquer import dele."""
    if "maria_cacau" in sys.modules:
        raise DriverError("O maria_cacau já foi importado; a versão não pode mais ser trocada.")
    sys.path.insert(0, str(path))


def missing() -> list[str]:
    """O que o driver usa do app e a versão carregada não tem."""
    absent = []
    for module, name in NEEDED:
        try:
            found = hasattr(importlib.import_module(module), name)
        except ImportError:
            found = False
        if not found:
            absent.append(f"{module}.{name}")
    try:
        bus = importlib.import_module("maria_cacau.core.bus").bus
        absent += [f"maria_cacau.core.bus.bus.{name}" for name in _SIGNALS if not hasattr(bus, name)]
    except (ImportError, AttributeError):
        pass
    return absent


def check(path: Path) -> None:
    """Levanta `DriverError` dizendo o que falta na versão de `path`."""
    absent = missing()
    if absent:
        raise DriverError(f"A versão em {path} não tem o que o driver precisa: {', '.join(absent)}.")
