"""ViewModel da feature Auth: executa o UseCase em background e emite resultados via signals."""

from maria_cacau.core.background_tasks import BackgroundTasks
from maria_cacau.core.bus import bus
from maria_cacau.core.error import ErrorModel, unexpected_error

from ..domain.signals import signals
from ..domain.use_case import AuthUseCase


class AuthViewModel:
    def __init__(self) -> None:
        self.use_case = AuthUseCase()
        self.tasks = BackgroundTasks()


    def configure(self, path: str) -> None:
        self.tasks.submit(lambda: self._configure(path))

    def _configure(self, path: str) -> None:
        try:
            self.use_case.configure(path)
            bus.credentials_configured.emit()
        except ErrorModel as e:
            signals.error.emit(e)
        except Exception as e:
            signals.error.emit(unexpected_error(e))


    def clear(self) -> None:
        self.tasks.submit(self._clear)

    def _clear(self) -> None:
        try:
            if self.use_case.clear():
                bus.credentials_cleared.emit()
        except Exception as e:
            signals.error.emit(unexpected_error(e))

