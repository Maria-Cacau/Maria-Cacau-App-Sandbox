"""ViewModel da feature Meta Conversion: executa o UseCase em background e emite resultados via signals."""

from maria_cacau.core.background_tasks import BackgroundTasks
from maria_cacau.core.error import ErrorModel, unexpected_error

from ..domain.signals import signals
from ..domain.use_case import MetaConversionUseCase


class MetaConversionViewModel:
    def __init__(self) -> None:
        self.use_case = MetaConversionUseCase()
        self.tasks = BackgroundTasks()

    def connect(self) -> None:
        self.tasks.submit(self._connect)

    def search(self, number: str) -> None:
        self.tasks.submit(lambda: self._search(number))

    def send(self, number: str) -> None:
        self.tasks.submit(lambda: self._send(number))

    def _connect(self) -> None:
        try:
            self.use_case.connect()
        except ErrorModel as e:
            signals.connect_failed.emit(e)
        except Exception as e:
            signals.connect_failed.emit(unexpected_error(e))

    def _search(self, number: str) -> None:
        try:
            signals.order_loaded.emit(self.use_case.get_order(number))
        except ErrorModel as e:
            signals.order_failed.emit(e)
        except Exception as e:
            signals.order_failed.emit(unexpected_error(e))

    def _send(self, number: str) -> None:
        try:
            signals.sent.emit(self.use_case.send(number))
        except ErrorModel as e:
            signals.send_failed.emit(e)
        except Exception as e:
            signals.send_failed.emit(unexpected_error(e))
