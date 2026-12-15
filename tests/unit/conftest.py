"""Isolamento automático dos testes unitários: sem rede, sem cofre do sistema, pasta de dados
limpa a cada teste, sessão e demais globais do app restaurados. Nada aqui abre janela nem usa a
sessão compartilhada dos testes de tela.

O estado zerado está em `tests/support/isolation.py`; `os.environ` não é coberto (usar `monkeypatch`)."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.support.isolation import isolated_state as _isolated_state

_UNIT_DIR = Path(__file__).parent
_TIMEOUT_SECONDS = 5


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Teste unitário que trava reprova em segundos; os testes de tela mantêm o limite do projeto."""
    for item in items:
        if _UNIT_DIR in item.path.parents and item.get_closest_marker("timeout") is None:
            item.add_marker(pytest.mark.timeout(_TIMEOUT_SECONDS))


@pytest.fixture(autouse=True)
def isolated_state() -> Iterator[None]:
    with _isolated_state():
        yield
