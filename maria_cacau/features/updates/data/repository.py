import re
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from maria_cacau.core.environment import DATA_DIR
from maria_cacau.core.storage import CacheStorage

from ..constants import ASSET_URL_PREFIX
from ..domain.errors import UpdateError, UpdateVerificationError
from ..domain.models import ReleaseModel, parse_version
from .data_source import UpdatesDataSource
from .signature import is_signed

_SHA256_RE = re.compile(r'[0-9a-fA-F]{64}')
_CHECK_KEY = 'update-check'


def _parse_release(raw: object) -> ReleaseModel:
    """O manifesto vem da rede: só um asset do release oficial é aceito, nunca outro endereço."""
    if not isinstance(raw, dict):
        raise UpdateError('Manifesto de atualização inválido.')
    version, url, sha256, size = (raw.get(k) for k in ('version', 'url', 'sha256', 'size'))
    if not isinstance(version, str) or not isinstance(url, str) or not isinstance(sha256, str):
        raise UpdateError('Manifesto de atualização incompleto.')
    if isinstance(size, bool) or not isinstance(size, int) or size <= 0:
        raise UpdateError('Tamanho inválido no manifesto de atualização.')
    try:
        parse_version(version)
    except ValueError as error:
        raise UpdateError(str(error)) from error
    if not url.startswith(ASSET_URL_PREFIX):
        raise UpdateError('Endereço do arquivo de atualização não é do release oficial.')
    if not _SHA256_RE.fullmatch(sha256):
        raise UpdateError('Hash inválido no manifesto de atualização.')
    return ReleaseModel(version=version, url=url, sha256=sha256.lower(), size=size)


class UpdatesRepository:
    def __init__(self) -> None:
        self._source = UpdatesDataSource()
        self._cache  = CacheStorage(DATA_DIR)

    def fetch_latest(self) -> ReleaseModel:
        manifest = self._source.fetch_manifest()
        if not isinstance(manifest, dict) or not is_signed(manifest):
            raise UpdateVerificationError('O manifesto não foi assinado por uma chave do app.')
        return _parse_release(manifest)

    def read_ready(self) -> ReleaseModel | None:
        """Versão já baixada, ou `None` se não há arquivo ou os dados dele não servem mais."""
        try:
            return _parse_release(self._source.read_metadata())
        except UpdateError:
            return None

    def download(
        self,
        release: ReleaseModel,
        on_progress: Callable[[int], None],
        cancelled: Callable[[], bool],
    ) -> None:
        self._source.download(release, on_progress, cancelled)

    def prepare_installer(self, release: ReleaseModel) -> Path:
        """Confere o arquivo de novo antes de extrair: ele pode ter mudado no disco desde o download."""
        self._source.verify(release)
        return self._source.extract_installer()

    def clear(self) -> None:
        self._source.clear()

    def last_check(self) -> datetime | None:
        raw = self._cache.retrieve(_CHECK_KEY)
        try:
            return datetime.fromisoformat(raw) if raw else None
        except (TypeError, ValueError):
            return None

    def save_last_check(self, moment: datetime) -> None:
        self._cache.save(moment.isoformat(), _CHECK_KEY)
