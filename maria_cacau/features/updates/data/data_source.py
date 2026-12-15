"""Origem dos dados da atualização: o manifesto na release e o arquivo baixado, guardado em disco."""

import hashlib
import json
import shutil
import zipfile
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path

import requests

from maria_cacau.core.environment import DATA_DIR

from ..constants import (DOWNLOAD_CHUNK_SIZE, DOWNLOAD_TIMEOUT,
                         MANIFEST_TIMEOUT, MANIFEST_URL)
from ..domain.errors import UpdateCancelledError, UpdateVerificationError
from ..domain.models import ReleaseModel


class UpdatesDataSource:
    def __init__(self) -> None:
        self._dir   = DATA_DIR / 'updates'
        self._zip   = self._dir / 'update.zip'
        self._part  = self._dir / 'update.zip.part'
        self._meta  = self._dir / 'release.json'
        self._setup = self._dir / 'setup.exe'

    ## Manifesto

    def fetch_manifest(self) -> object:
        response = requests.get(MANIFEST_URL, timeout=MANIFEST_TIMEOUT)
        response.raise_for_status()
        return response.json()

    ## Arquivo baixado

    def download(
        self,
        release: ReleaseModel,
        on_progress: Callable[[int], None],
        cancelled: Callable[[], bool],
    ) -> None:
        self.clear()
        self._dir.mkdir(parents=True, exist_ok=True)
        try:
            self._download_part(release, on_progress, cancelled)
            self._promote_part(release)
        except BaseException:
            self._part.unlink(missing_ok=True)
            raise

    def _download_part(
        self,
        release: ReleaseModel,
        on_progress: Callable[[int], None],
        cancelled: Callable[[], bool],
    ) -> None:
        """Grava em disco calculando o hash, para não ler o arquivo de novo no fim."""
        digest   = hashlib.sha256()
        received = 0
        with (
            requests.get(release.url, stream=True, timeout=DOWNLOAD_TIMEOUT) as response,
            open(self._part, 'wb') as file,
        ):
            response.raise_for_status()
            for chunk in response.iter_content(DOWNLOAD_CHUNK_SIZE):
                if cancelled():
                    raise UpdateCancelledError('Download cancelado.')
                received += len(chunk)
                if received > release.size:
                    raise UpdateVerificationError('O arquivo é maior que o esperado.')
                file.write(chunk)
                digest.update(chunk)
                on_progress(received)
        if received != release.size:
            raise UpdateVerificationError('O arquivo baixado está incompleto.')
        if digest.hexdigest() != release.sha256:
            raise UpdateVerificationError('O hash do arquivo baixado não confere.')

    def _promote_part(self, release: ReleaseModel) -> None:
        """Só o arquivo conferido ganha o nome final: existir `update.zip` já quer dizer pronto."""
        self._part.replace(self._zip)
        self._meta.write_text(json.dumps(asdict(release)), encoding='utf-8')

    def read_metadata(self) -> object | None:
        """Dados da versão baixada; `None` sem arquivo pronto. Não confere o hash: isso é do `verify`."""
        if not self._zip.is_file():
            return None
        try:
            return json.loads(self._meta.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return None

    def verify(self, release: ReleaseModel) -> None:
        if not self._zip.is_file():
            raise UpdateVerificationError('O arquivo da atualização não existe.')
        digest = hashlib.sha256()
        with open(self._zip, 'rb') as file:
            for chunk in iter(lambda: file.read(DOWNLOAD_CHUNK_SIZE), b''):
                digest.update(chunk)
        if digest.hexdigest() != release.sha256:
            raise UpdateVerificationError('O hash do arquivo da atualização não confere.')

    def extract_installer(self) -> Path:
        """Grava sempre em `setup.exe`: o nome do membro do zip nunca decide o caminho de destino."""
        try:
            with zipfile.ZipFile(self._zip) as archive:
                executables = [m for m in archive.infolist()
                               if not m.is_dir() and m.filename.lower().endswith('.exe')]
                if len(executables) != 1:
                    raise UpdateVerificationError('O zip deve conter exatamente um instalador.')
                with archive.open(executables[0]) as source, open(self._setup, 'wb') as target:
                    shutil.copyfileobj(source, target)
        except (zipfile.BadZipFile, OSError) as error:
            raise UpdateVerificationError('O arquivo da atualização não pôde ser aberto.') from error
        return self._setup

    def clear(self) -> None:
        """Ignora erro: logo após reabrir, o `setup.exe` ainda pode estar em uso pelo instalador."""
        shutil.rmtree(self._dir, ignore_errors=True)
