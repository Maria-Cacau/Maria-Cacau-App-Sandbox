"""O app confia só na chave de teste, e a pasta `updates` some ao fim de cada teste.

Remove a pasta `updates` da pasta de dados ao fim de cada teste: o isolamento apaga os arquivos,
mas a pasta vazia sobraria e apareceria na listagem dos testes de outras áreas."""

import shutil
from collections.abc import Iterator

import pytest

from maria_cacau.core.environment import DATA_DIR
from maria_cacau.features.updates.data import signature as signature_module
from tests.support.signing import TEST_PUBLIC_KEY


@pytest.fixture(autouse=True)
def _test_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(signature_module, 'PUBLIC_KEYS', (TEST_PUBLIC_KEY,))


@pytest.fixture(autouse=True)
def _no_updates_dir_left() -> Iterator[None]:
    yield
    shutil.rmtree(DATA_DIR / 'updates', ignore_errors=True)
