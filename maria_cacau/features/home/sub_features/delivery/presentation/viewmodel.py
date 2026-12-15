"""ViewModel da feature Delivery: executa o UseCase em background e emite resultados via signals."""

from maria_cacau.core.background_tasks import BackgroundTasks
from maria_cacau.core.error import ErrorModel, unexpected_error

from ..domain.signals import signals
from ..domain.use_case import DeliveryUseCase


class DeliveryViewModel:
    def __init__(self) -> None:
        self.use_case = DeliveryUseCase()
        self.tasks = BackgroundTasks()

    def on_generate(self, date: str) -> None:
        self.tasks.submit(lambda: self._fetch(date))

    def _fetch(self, date: str) -> None:
        try:
            summary = self.use_case.get_summary(date)
            signals.report_generated.emit(summary)
        except ErrorModel as e:
            signals.error.emit(e)
        except Exception as e:
            signals.error.emit(unexpected_error(e))
