import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime
from typing import Final

from PyQt6.QtCore import QTimer

from maria_cacau.assets import strings
from maria_cacau.core.app_info import APP_INFO, AppChannel
from maria_cacau.core.background_tasks import BackgroundTasks
from maria_cacau.core.ids import UpdatesId
from maria_cacau.core.observability import observability

from ..constants import PROGRESS_INTERVAL, READINESS_INTERVAL_MS
from ..domain.errors import (InstallNotAppliedError, UpdateCancelledError,
                             UpdateVerificationError)
from ..domain.events import FeatureEvents
from ..domain.models import UpdateOfferModel, UpdateState, UpdateStatusModel
from ..domain.signals import signals
from ..domain.use_cases import (InstallOutcome, InstallUpdateUseCase,
                                PendingInstall, UpdatesUseCase)

_BUSY: Final = {UpdateState.CHECKING, UpdateState.DOWNLOADING, UpdateState.WAITING, UpdateState.INSTALLING}
_DOWNLOADABLE: Final = {UpdateState.AVAILABLE, UpdateState.DOWNLOAD_FAILED, UpdateState.VERIFY_FAILED}
_INSTALLABLE: Final = {UpdateState.READY, UpdateState.INSTALL_FAILED}


class UpdatesViewModel:
    """Um por app: rodapé, pop-up e Configurações mostram o mesmo estado."""

    def __init__(self) -> None:
        self.use_case  = UpdatesUseCase()
        self.install_use_case = InstallUpdateUseCase()
        self.pending_install = PendingInstall()
        # Fora do BackgroundTasks: a atualização espera as outras features, não a si mesma.
        self.executor  = ThreadPoolExecutor(max_workers=1)
        self._status   = UpdateStatusModel()
        self._lock     = threading.RLock()
        self._cancel   = threading.Event()
        self._before_wait = self._status

    @property
    def status(self) -> UpdateStatusModel:
        return self._status

    @property
    def enabled(self) -> bool:
        return APP_INFO.channel is AppChannel.STABLE

    def last_check(self) -> datetime | None:
        return self.use_case.last_check()

    # --- verificação ---

    def start(self) -> None:
        """Verificação de abertura: além do estado, avisa a tela quando há algo a oferecer."""
        self._resolve_pending_install()
        self._begin_check(on_launch=True)

    def _resolve_pending_install(self) -> None:
        outcome = self.pending_install.resolve()
        if outcome is InstallOutcome.APPLIED:
            observability.log(FeatureEvents.INSTALL_APPLIED, version=APP_INFO.version)
        elif outcome is InstallOutcome.NOT_APPLIED:
            observability.log(FeatureEvents.INSTALL_NOT_APPLIED, version=APP_INFO.version)
            signals.install_not_applied.emit(InstallNotAppliedError(APP_INFO.version))

    def check(self) -> None:
        self._begin_check(on_launch=False)

    def _begin_check(self, on_launch: bool) -> None:
        if not self.enabled:
            return
        with self._lock:
            previous = self._status
            if previous.state in _BUSY:
                return
            self._set_status(replace(previous, state=UpdateState.CHECKING))
        self.executor.submit(self._run_check, previous, on_launch)

    def _run_check(self, previous: UpdateStatusModel, on_launch: bool) -> None:
        try:
            result = self.use_case.check()
            if previous.release and result.release and previous.release.version == result.release.version:
                result = replace(result, failures=previous.failures)
            if result.state in (UpdateState.AVAILABLE, UpdateState.READY):
                observability.log(FeatureEvents.VERSION_FOUND, version=result.release.version)
        except Exception as error:
            observability.log(FeatureEvents.CHECK_FAILED, error=f'{type(error).__name__}: {error}')
            result = previous
            if previous.release is None:
                # Sem internet, mas o arquivo de uma abertura anterior já está no disco.
                try:
                    ready = self.use_case.pending()
                except Exception:
                    ready = None
                if ready is not None:
                    result = UpdateStatusModel(UpdateState.READY, release=ready)
        self._set_status(result)
        if on_launch and result.state in (UpdateState.AVAILABLE, UpdateState.READY):
            signals.found_on_launch.emit(self._offer_for(result))

    @staticmethod
    def _offer_for(status: UpdateStatusModel) -> UpdateOfferModel:
        new = status.release.version
        if status.state is UpdateState.READY:
            return UpdateOfferModel(
                title=strings.UPDATES_DLG_READY_TITLE,
                message=strings.UPDATES_DLG_READY_MSG.format(new=new),
                confirm_text=strings.UPDATES_BTN_INSTALL,
                identifier=UpdatesId.DIALOG_READY,
            )
        return UpdateOfferModel(
            title=strings.UPDATES_DLG_AVAILABLE_TITLE,
            message=strings.UPDATES_DLG_AVAILABLE_MSG.format(new=new, current=APP_INFO.version),
            confirm_text=strings.UPDATES_BTN_DOWNLOAD,
            identifier=UpdatesId.DIALOG_AVAILABLE,
        )

    def accept_offer(self) -> None:
        """Resposta ao pop-up de abertura: versão já baixada instala direto, versão nova é baixada."""
        if self._status.state is UpdateState.READY:
            self.install()
        else:
            self.download()

    # --- download ---

    def download(self) -> None:
        with self._lock:
            current = self._status
            if current.state not in _DOWNLOADABLE or current.release is None:
                return
            self._cancel.clear()
            self._set_status(replace(current, state=UpdateState.DOWNLOADING, received=0))
        self.executor.submit(self._run_download, current)

    def cancel(self) -> None:
        """Interrompe o download em curso; sem download, não tem efeito."""
        self._cancel.set()

    def _run_download(self, before: UpdateStatusModel) -> None:
        release   = before.release
        last_emit = 0.0

        def on_progress(received: int) -> None:
            nonlocal last_emit
            now = time.monotonic()
            if now - last_emit < PROGRESS_INTERVAL:
                return
            last_emit = now
            self._set_status(replace(self._status, received=received))

        try:
            self.use_case.download(release, on_progress, self._cancel.is_set)
        except UpdateCancelledError:
            result = replace(before, state=UpdateState.AVAILABLE, received=0)
        except UpdateVerificationError as error:
            observability.log(FeatureEvents.FILE_REJECTED, error=str(error))
            result = replace(before, state=UpdateState.VERIFY_FAILED, received=0,
                             failures=before.failures + 1)
        except Exception as error:
            observability.log(FeatureEvents.DOWNLOAD_FAILED, error=f'{type(error).__name__}: {error}')
            result = replace(before, state=UpdateState.DOWNLOAD_FAILED, received=0,
                             failures=before.failures + 1)
        else:
            observability.log(FeatureEvents.DOWNLOADED, version=release.version)
            result = replace(before, state=UpdateState.READY, received=release.size, failures=0)
        self._set_status(result)

    # --- instalação ---

    def install(self) -> None:
        with self._lock:
            current = self._status
            if current.state not in _INSTALLABLE or current.release is None:
                return
            self._before_wait = current
            self._set_status(replace(current, state=UpdateState.WAITING))
        self._install_when_ready()

    def cancel_wait(self) -> None:
        """Desiste de atualizar enquanto espera; com a instalação já iniciada, não tem efeito."""
        with self._lock:
            if self._status.state is UpdateState.WAITING:
                self._set_status(self._before_wait)

    def _install_when_ready(self) -> None:
        with self._lock:
            if self._status.state is not UpdateState.WAITING:
                return
            if not BackgroundTasks.all_finished():
                QTimer.singleShot(READINESS_INTERVAL_MS, self._install_when_ready)
                return
            self._set_status(replace(self._before_wait, state=UpdateState.INSTALLING))
        self.executor.submit(self._run_install, self._before_wait)

    def _run_install(self, before: UpdateStatusModel) -> None:
        try:
            self.install_use_case.execute(before.release)
        except UpdateVerificationError as error:
            observability.log(FeatureEvents.FILE_REJECTED, error=str(error))
            self.use_case.clear()
            self._set_status(replace(before, state=UpdateState.VERIFY_FAILED, received=0,
                                     failures=before.failures + 1))
        except Exception as error:
            observability.log(FeatureEvents.INSTALL_FAILED, error=f'{type(error).__name__}: {error}')
            self._set_status(replace(before, state=UpdateState.INSTALL_FAILED,
                                     failures=before.failures + 1))
        else:
            observability.log(FeatureEvents.INSTALL_STARTED, version=before.release.version)
            signals.install_started.emit()

    def _set_status(self, status: UpdateStatusModel) -> None:
        """Único ponto que muda o estado: quem abrir uma tela depois lê `status` e acompanha o signal."""
        with self._lock:
            self._status = status
            signals.status_changed.emit(status)


updates: Final = UpdatesViewModel()
