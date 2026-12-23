"""`track_api_usage`, `start_api_usage` e `current_api_usage`: contagem de chamadas à API da planilha.

Cenários:
- `start_api_usage` abre uma contagem zerada, que `current_api_usage` devolve; abrir outra zera de novo;
- sem contagem aberta, a chamada passa sem erro e nada é contado;
- GET conta leitura, qualquer outro método (POST, PUT, DELETE) conta escrita, em maiúscula ou minúscula;
- o método vale posicional ou nomeado, e a chamada original recebe os mesmos argumentos e devolve o mesmo
  resultado;
- cada chamada soma 1.

Fora deste arquivo: o evento enviado ao observador por request (`test_server.py`).
"""

import contextvars
from collections.abc import Iterator

import pytest

from maria_cacau_backend.data_source import current_api_usage, start_api_usage
from maria_cacau_backend.data_source._usage import _current, track_api_usage


class FakeHttpClient:
    """Mock: client HTTP que anota os argumentos de cada `request` e devolve uma resposta fixa."""

    def __init__(self) -> None:
        self.calls: list[tuple[tuple, dict]] = []

    def request(self, *args: object, **kwargs: object) -> str:
        self.calls.append((args, kwargs))
        return "resposta"


def tracked() -> FakeHttpClient:
    client = FakeHttpClient()
    track_api_usage(client)
    return client


@pytest.fixture(autouse=True)
def fresh_context() -> Iterator[None]:
    start_api_usage()
    yield
    _current.set(None)


class TestApiUsageLifecycle:
    def test_start_opens_a_zeroed_usage(self) -> None:
        """A contagem nova começa em zero e é a que `current_api_usage` devolve."""
        # Given / When
        usage = start_api_usage()

        # Then
        assert current_api_usage() is usage
        assert (usage.reads, usage.writes) == (0, 0)

    def test_start_again_resets_the_counts(self) -> None:
        """Uma nova request não herda a contagem da anterior."""
        # Given
        client = tracked()
        client.request("GET", "u")

        # When
        usage = start_api_usage()

        # Then
        assert (usage.reads, usage.writes) == (0, 0)


class TestTrackApiUsage:
    @pytest.mark.parametrize("method", ["GET", "get", "Get"])
    def test_get_counts_a_read(self, method: str) -> None:
        """GET, em qualquer caixa, é leitura."""
        # Given
        client = tracked()

        # When
        client.request(method, "https://sheets/x")

        # Then
        usage = current_api_usage()
        assert (usage.reads, usage.writes) == (1, 0)

    @pytest.mark.parametrize("method", ["POST", "PUT", "DELETE", "post"])
    def test_other_methods_count_a_write(self, method: str) -> None:
        """Todo método que não é GET é escrita."""
        # Given
        client = tracked()

        # When
        client.request(method, "https://sheets/x")

        # Then
        usage = current_api_usage()
        assert (usage.reads, usage.writes) == (0, 1)

    def test_method_as_keyword_is_read(self) -> None:
        """O método nomeado também é lido."""
        # Given
        client = tracked()

        # When
        client.request(method="GET", url="https://sheets/x")
        client.request(method="POST", url="https://sheets/x")

        # Then
        usage = current_api_usage()
        assert (usage.reads, usage.writes) == (1, 1)

    def test_each_call_adds_one(self) -> None:
        """Três leituras e duas escritas somam 3 e 2."""
        # Given
        client = tracked()

        # When
        for method in ["GET", "POST", "GET", "PUT", "GET"]:
            client.request(method, "u")

        # Then
        usage = current_api_usage()
        assert (usage.reads, usage.writes) == (3, 2)

    def test_original_call_gets_the_same_arguments_and_result(self) -> None:
        """A chamada original segue intacta: mesmos argumentos, mesmo retorno."""
        # Given
        client = FakeHttpClient()
        original_calls = client.calls
        track_api_usage(client)

        # When
        result = client.request("GET", "u", params={"a": 1})

        # Then
        assert result == "resposta"
        assert original_calls == [(("GET", "u"), {"params": {"a": 1}})]

    def test_without_open_usage_nothing_is_counted_and_call_passes(self) -> None:
        """Fora de uma request do back (sem contagem aberta) a chamada passa e nada é contado."""
        # Given
        client = tracked()

        def run() -> tuple[object, object]:
            return client.request("GET", "u"), current_api_usage()

        # When
        result, usage = contextvars.Context().run(run)

        # Then
        assert result == "resposta"
        assert usage is None
