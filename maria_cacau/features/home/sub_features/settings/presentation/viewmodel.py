"""ViewModel da tela de Configurações: monta a tela em background e emite o resultado via signals."""

from concurrent.futures import ThreadPoolExecutor

from maria_cacau.core.error import ErrorModel, unexpected_error

from ..domain.models import LinkCheckModel
from ..domain.signals import signals
from ..domain.use_case import SettingsUseCase


class SettingsViewModel:
    def __init__(self) -> None:
        self.use_case = SettingsUseCase()
        self.executor = ThreadPoolExecutor(max_workers=1)

    def load(self) -> None:
        self.executor.submit(self._load)

    def check_link(self, link: str) -> LinkCheckModel:
        """Leitura do cache local, sem necessidade de thread."""
        return self.use_case.check_link(link)

    def _load(self) -> None:
        try:
            signals.screen_loaded.emit(self.use_case.get_screen())
        except ErrorModel as e:
            signals.screen_failed.emit(e)
        except Exception as e:
            signals.screen_failed.emit(unexpected_error(e))
