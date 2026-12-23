"""Dublês das rotas: serviço que só anota a chamada e fonte de dados que só informa se está pronta."""


class CallSpy:
    """Mock: serviço de rota; qualquer método chamado anota (nome, argumentos) e devolve `result`
    ou levanta `error`."""

    def __init__(self, result: object = None, error: Exception | None = None) -> None:
        self.calls: list[tuple[str, tuple]] = []
        self._result = result
        self._error = error

    def __getattr__(self, name: str):
        def method(*args: object) -> object:
            self.calls.append((name, args))
            if self._error is not None:
                raise self._error
            return self._result

        return method


class DataSourceStub:
    """Mock: fonte de dados que só informa se está pronta."""

    def __init__(self, ready: bool) -> None:
        self._ready = ready

    def is_ready(self) -> bool:
        return self._ready
