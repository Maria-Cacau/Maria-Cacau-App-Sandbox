"""Controllers da feature Atualizações: rodapé com pop-ups e seção de Configurações."""

from collections.abc import Callable

from mc_designsystem.components import (DSDialog, DSDialogAction,
                                        DSDialogActionRole, DSDialogModel)
from mc_designsystem.tokens import DSStatusType
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication

from maria_cacau import __app_name__
from maria_cacau.assets import strings
from maria_cacau.core.app_info import APP_INFO
from maria_cacau.core.background_tasks import BackgroundTasks
from maria_cacau.core.error import ErrorModel

from ..constants import QUIT_DELAY_MS, READINESS_INTERVAL_MS
from ..domain.models import UpdateOfferModel, UpdateState, UpdateStatusModel
from ..domain.signals import signals
from .footer_view import UpdatesFooterView
from .progress_dialogs import UpdatesInstallingDialog, UpdatesWaitingDialog
from .section_view import UpdatesSectionView
from .viewmodel import updates


class UpdatesController:
    def __init__(self) -> None:
        self.footer = UpdatesFooterView()
        self._dialog: DSDialog | None = None
        self._setup_actions()

    def _setup_actions(self) -> None:
        self.footer.download_requested.connect(updates.download)
        self.footer.install_requested.connect(updates.install)
        self.footer.cancel_requested.connect(updates.cancel)

        signals.status_changed.connect(self.handle_status_changed)
        signals.found_on_launch.connect(self.handle_found_on_launch)
        signals.install_started.connect(self.handle_install_started)
        signals.install_not_applied.connect(self.handle_install_not_applied)
        QApplication.instance().aboutToQuit.connect(updates.cancel)

    def check(self) -> None:
        updates.start()

    ## Respostas

    def handle_status_changed(self, status: UpdateStatusModel) -> None:
        self.footer.show_status(status)
        if status.state is UpdateState.WAITING and not BackgroundTasks.all_finished():
            self._open_dialog(UpdatesWaitingDialog, on_close=updates.cancel_wait)
        elif status.state is UpdateState.INSTALLING:
            self._open_dialog(UpdatesInstallingDialog)
        else:
            self._close_dialog()

    def handle_found_on_launch(self, offer: UpdateOfferModel) -> None:
        if self._ask(offer):
            updates.accept_offer()

    def handle_install_started(self) -> None:
        QTimer.singleShot(QUIT_DELAY_MS, QApplication.quit)

    def handle_install_not_applied(self, error: ErrorModel) -> None:
        window = self.footer.window()
        if not window.isVisible():
            QTimer.singleShot(READINESS_INTERVAL_MS, lambda: self.handle_install_not_applied(error))
            return
        DSDialog.message(window, error.to_popup())

    ## Interno

    def _ask(self, offer: UpdateOfferModel) -> bool:
        confirm = DSDialogAction(offer.confirm_text, DSDialogActionRole.PRIMARY, default=True)
        dialog = DSDialog(
            self.footer.window(),
            title=offer.title,
            window_title=__app_name__,
            model=DSDialogModel(offer.title, offer.message, DSStatusType.INFO),
            actions=[confirm, DSDialogAction(strings.UPDATES_DLG_LATER, DSDialogActionRole.CANCEL)],
            identifier=offer.identifier,
        )
        chosen = dialog.exec()
        dialog.deleteLater()
        return chosen is confirm

    def _open_dialog(self, kind: type[DSDialog], on_close: Callable[[], None] | None = None) -> None:
        if isinstance(self._dialog, kind):
            return
        self._close_dialog()
        self._dialog = kind(self.footer.window())
        if on_close is not None:
            self._dialog.rejected.connect(on_close)
        self._dialog.open()

    def _close_dialog(self) -> None:
        if self._dialog is not None:
            dialog, self._dialog = self._dialog, None
            dialog.close()
            dialog.deleteLater()


class UpdatesSectionController:
    def __init__(self) -> None:
        self.view = UpdatesSectionView(updates.enabled)
        self._state = updates.status.state
        self._setup_actions()
        self._refresh_details()
        self.view.show_status(updates.status)

    def _setup_actions(self) -> None:
        self.view.check_requested.connect(updates.check)
        self.view.download_requested.connect(updates.download)
        self.view.install_requested.connect(updates.install)
        signals.status_changed.connect(self.handle_status_changed)

    def _refresh_details(self) -> None:
        self.view.show_details(APP_INFO, updates.last_check())

    ## Respostas

    def handle_status_changed(self, status: UpdateStatusModel) -> None:
        if status.state is not self._state:
            self._state = status.state
            self._refresh_details()
        self.view.show_status(status)
