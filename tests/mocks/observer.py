"""Dublê do observador do backend: guarda cada evento e seus dados em vez de descartar."""

from enum import Enum


class ObserverSpy:
    """Spy: anota cada chamada de `log` como (evento, dados)."""

    def __init__(self) -> None:
        self.calls: list[tuple[Enum, dict]] = []

    def log(self, event: Enum, **extra: object) -> None:
        self.calls.append((event, extra))

    @property
    def events(self) -> list[Enum]:
        return [event for event, _ in self.calls]
