"""Falhas da planilha de teste: desligadas por padrão e zeradas ao fim de cada teste."""

from collections.abc import Callable, Iterator

import pytest

from maria_cacau.testing import (fail_next_connect, fail_next_meta_post,
                                 fail_next_read, received_meta_events,
                                 reset_faults, reset_meta_post)


@pytest.fixture
def sheet_fault() -> Iterator[Callable[[Exception], None]]:
    yield fail_next_read
    unconsumed = reset_faults()
    assert unconsumed == 0, f"{unconsumed} falha(s) da planilha não foram consumidas"


@pytest.fixture
def connect_fault() -> Iterator[Callable[[Exception], None]]:
    """Recusa do backend à credencial: a próxima conexão da planilha levanta a exceção dada."""
    yield fail_next_connect
    unconsumed = reset_faults()
    assert unconsumed == 0, f"{unconsumed} falha(s) de conexão não foram consumidas"


@pytest.fixture
def meta_fault() -> Iterator[Callable[[Exception | object], None]]:
    """Falhas da Meta falsa: a exceção dada é levantada na chamada, e uma resposta de
    `meta_error_response` é devolvida por ela."""
    yield fail_next_meta_post
    unconsumed = reset_meta_post()
    assert unconsumed == 0, f"{unconsumed} falha(s) da Meta não foram consumidas"


@pytest.fixture
def meta_events() -> Iterator[Callable[[], list[dict]]]:
    """Eventos que a Meta falsa recebeu no teste, um por chamada."""
    yield received_meta_events
    reset_meta_post()
