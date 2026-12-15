"""Dublê do log do app: guarda cada evento e seus dados em vez de gravar no arquivo."""

from enum import Enum

import pytest

from maria_cacau.core.observability import observability


class LogSpy:
    """Spy: anota cada chamada de `observability.log` como (evento, dados)."""

    def __init__(self) -> None:
        self.calls: list[tuple[Enum, dict]] = []

    def __call__(self, event: Enum, **extra: object) -> None:
        self.calls.append((event, extra))

    @property
    def events(self) -> list[Enum]:
        return [event for event, _ in self.calls]


def spy_log(monkeypatch: pytest.MonkeyPatch) -> LogSpy:
    """Troca `observability.log` por um `LogSpy` pelo tempo do teste."""
    spy = LogSpy()
    monkeypatch.setattr(observability, "log", spy)
    return spy
