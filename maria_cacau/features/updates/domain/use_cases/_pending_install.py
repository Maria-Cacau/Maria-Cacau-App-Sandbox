"""Marca da instalação em andamento: na abertura seguinte separa o instalador que falhou da atualização concluída."""

import contextlib
import json
import time
from enum import Enum

from maria_cacau.core.app_info import APP_INFO
from maria_cacau.core.environment import DATA_DIR

from ...constants import INSTALL_GRACE, INSTALL_PENDING_NAME
from ..models import ReleaseModel


class InstallOutcome(Enum):
    APPLIED     = 'applied'
    NOT_APPLIED = 'not_applied'


class PendingInstall:
    def __init__(self) -> None:
        self._file = DATA_DIR / INSTALL_PENDING_NAME

    def record(self, release: ReleaseModel) -> None:
        """Best-effort: sem a marca a instalação segue, só não há aviso se ela falhar."""
        marker = {'target': release.version, 'current': APP_INFO.version, 'created_at': time.time()}
        with contextlib.suppress(OSError):
            self._file.write_text(json.dumps(marker), encoding='utf-8')

    def discard(self) -> None:
        self._file.unlink(missing_ok=True)

    def resolve(self) -> InstallOutcome | None:
        """Decide a instalação anterior e apaga a marca; `None` quando não há o que avisar.

        Reaberto dentro da carência, o instalador ainda pode estar trocando os arquivos: a marca
        fica para a próxima abertura. Fora dela, só a versão de destino conta como atualizada.
        """
        try:
            marker = json.loads(self._file.read_text(encoding='utf-8'))
            previous, target = str(marker['current']), str(marker['target'])
            created_at = float(marker['created_at'])
        except (OSError, ValueError, KeyError, TypeError):
            self.discard()
            return None
        if time.time() - created_at < INSTALL_GRACE:
            return None
        self.discard()
        if APP_INFO.version == target:
            return InstallOutcome.APPLIED
        if APP_INFO.version == previous:
            return InstallOutcome.NOT_APPLIED
        return None
