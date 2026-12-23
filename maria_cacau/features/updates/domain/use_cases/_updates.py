from collections.abc import Callable
from datetime import datetime

from maria_cacau.core.app_info import APP_INFO

from ...data import UpdatesRepository
from ..models import ReleaseModel, UpdateState, UpdateStatusModel


class UpdatesUseCase:
    def __init__(self) -> None:
        self.repository = UpdatesRepository()

    def pending(self) -> ReleaseModel | None:
        """Arquivo já baixado que ainda é mais novo que o app em execução; se o app já está na
        versão baixada (ou além), o instalador não serve mais e é apagado."""
        ready = self.repository.read_ready()
        if ready is not None and ready.is_newer_than(APP_INFO.version):
            return ready
        self.repository.clear()
        return None

    def check(self) -> UpdateStatusModel:
        latest = self.repository.fetch_latest()
        self.repository.save_last_check(datetime.now().astimezone())
        if not latest.is_newer_than(APP_INFO.version):
            self.repository.clear()
            return UpdateStatusModel(UpdateState.UP_TO_DATE, release=latest)
        ready = self.pending()
        if ready is not None and ready.version == latest.version and ready.sha256 == latest.sha256:
            return UpdateStatusModel(UpdateState.READY, release=latest)
        return UpdateStatusModel(UpdateState.AVAILABLE, release=latest)

    def download(
        self,
        release: ReleaseModel,
        on_progress: Callable[[int], None],
        cancelled: Callable[[], bool],
    ) -> None:
        self.repository.download(release, on_progress, cancelled)

    def clear(self) -> None:
        self.repository.clear()

    def last_check(self) -> datetime | None:
        return self.repository.last_check()
