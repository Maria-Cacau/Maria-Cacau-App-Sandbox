"""Isolamento automático: ambiente de teste (nada sai para a rede), observador vazio, sessão da Meta,
planilha e falhas programadas zerados a cada teste e devolvidos ao fim.

Não cobre `os.environ`: quem altera variável de ambiente usa `monkeypatch`."""

import socket
from collections.abc import Callable, Iterator

import pytest

from maria_cacau_backend import Environment
from maria_cacau_backend._runtime import runtime
from maria_cacau_backend.data_source import data_source
from maria_cacau_backend.features.meta import meta_session
from maria_cacau_backend.testing import (
    fail_next_meta_post,
    received_meta_events,
    reset_faults,
    reset_meta_post,
    reset_viacep_get,
)
from tests.mocks.observer import ObserverSpy
from tests.mocks.viacep import ViaCepGetSpy, install_viacep_spy

_DATA_SOURCE_FIELDS = ("_client", "_sheet_id", "_vm")


def _reset_doubles() -> None:
    reset_faults()
    reset_meta_post()
    reset_viacep_get()


@pytest.fixture(autouse=True)
def isolated_state() -> Iterator[None]:
    saved_runtime = (runtime.environment, runtime.observer)
    saved_credentials = meta_session.current()
    saved_source = {name: getattr(data_source, name) for name in _DATA_SOURCE_FIELDS}

    runtime.configure(Environment.TEST, None)
    meta_session.clear()
    vars(data_source).update(dict.fromkeys(_DATA_SOURCE_FIELDS))
    _reset_doubles()
    try:
        yield
    finally:
        _reset_doubles()
        vars(data_source).update(saved_source)
        if saved_credentials is None:
            meta_session.clear()
        else:
            meta_session.set(saved_credentials)
        runtime.environment, runtime.observer = saved_runtime


@pytest.fixture
def meta_fault() -> Iterator[Callable[[Exception | object], None]]:
    """Falhas da Meta falsa: a exceção dada é levantada na chamada, e uma resposta de
    `meta_error_response` é devolvida por ela."""
    yield fail_next_meta_post
    unconsumed = reset_meta_post()
    assert unconsumed == 0, f"{unconsumed} falha(s) da Meta não foram consumidas"


@pytest.fixture
def meta_events() -> Callable[[], list[dict]]:
    """Eventos que a Meta falsa recebeu no teste, um por chamada."""
    return received_meta_events


@pytest.fixture
def observer() -> ObserverSpy:
    """Observador que guarda os eventos do backend durante o teste."""
    spy = ObserverSpy()
    runtime.configure(runtime.environment, spy)
    return spy


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Teste que tenta abrir conexão reprova em vez de chegar à rede."""

    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("teste tentou abrir conexão de rede")

    monkeypatch.setattr(socket.socket, "connect", refuse)


@pytest.fixture
def viacep(monkeypatch: pytest.MonkeyPatch) -> ViaCepGetSpy:
    """Troca a resposta falsa do ViaCEP por um spy novo a cada teste."""
    return install_viacep_spy(monkeypatch)
