from enum import Enum, StrEnum
from typing import Protocol


class Environment(StrEnum):
    PROD = "prod"
    TEST = "test"


class AppEvent(Enum):
    ERROR = "ERROR"


class Observer(Protocol):
    def log(self, event: Enum, **extra) -> None: ...


class _NoOpObserver:
    def log(self, event: Enum, **extra) -> None:
        return None


class _Runtime:
    def __init__(self) -> None:
        self.environment: Environment = Environment.PROD
        self.observer: Observer = _NoOpObserver()

    def configure(self, environment: Environment, observer: Observer | None) -> None:
        self.environment = environment
        self.observer = observer if observer is not None else _NoOpObserver()


runtime = _Runtime()
