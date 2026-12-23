"""Controller da feature Meta Conversion: conecta signals da view ao ViewModel e trata respostas."""

from mc_designsystem.components import DSDialog, DSDialogModel

from maria_cacau.assets import strings
from maria_cacau.core.error import ErrorModel
from maria_cacau.core.observability import observability

from ..domain.events import FeatureEvents as ObsEv
from ..domain.models import ConversionScreenModel
from ..domain.signals import signals
from .view import MetaConversionView
from .viewmodel import MetaConversionViewModel

_ORDER_NOT_FOUND_CODE = "DS22"


class MetaConversionController:
    def __init__(self) -> None:
        self.view      = MetaConversionView()
        self.viewmodel = MetaConversionViewModel()
        self._number: str | None = None
        self._searched: str | None = None
        self._setup_actions()

    def _setup_actions(self) -> None:
        self.view.opened.connect(self.viewmodel.connect)
        self.view.search_requested.connect(self.on_search)
        self.view.send_requested.connect(self.on_send)

        signals.connect_failed.connect(self.handle_connect_failed)
        signals.order_loaded.connect(self.handle_order_loaded)
        signals.order_failed.connect(self.handle_order_failed)
        signals.sent.connect(self.handle_sent)
        signals.send_failed.connect(self.handle_send_failed)

    ## Ações

    def on_search(self) -> None:
        number = self.view.get_number().strip()
        if not number:
            return
        self._searched = number
        observability.log(ObsEv.SEARCH_ACTION)
        self.view.prepare_search()
        self.viewmodel.search(number)

    def on_send(self) -> None:
        if not self._number:
            return
        observability.log(ObsEv.SEND_ACTION)
        self.view.prepare_send()
        self.viewmodel.send(self._number)

    ## Respostas

    def handle_connect_failed(self, error: ErrorModel) -> None:
        self._log_error(error)
        self._show_error(error)

    def handle_order_loaded(self, screen: ConversionScreenModel) -> None:
        # O número devolvido pelo backend já vem completo (`26512` → `26512,0`) — é ele que vai no envio.
        self._number = screen.number
        self.view.show_screen(screen)

    def handle_order_failed(self, error: ErrorModel) -> None:
        self._number = None
        self._log_error(error)
        if error.code == _ORDER_NOT_FOUND_CODE:
            self.view.show_not_found(self._searched or "")
            return
        self.view.show_placeholder()
        self._show_error(error)

    def handle_sent(self, date: str) -> None:
        self.view.show_sent(date)
        observability.log(ObsEv.SENT, order=self._number)
        self._number = None

    def handle_send_failed(self, error: ErrorModel) -> None:
        self._log_error(error)
        self.view.show_send_failed(error.user_message)

    def _show_error(self, error: ErrorModel) -> None:
        DSDialog.message(self.view, DSDialogModel(
            title=strings.DLG_META_ERRO_TITULO.format(code=error.code),
            message=error.user_message,
        ))

    @staticmethod
    def _log_error(error: ErrorModel) -> None:
        observability.log(ObsEv.ERROR, code=error.code, dev_message=error.dev_message)
