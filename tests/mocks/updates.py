"""Dublês da feature de atualização: servidor de releases falso, executor que só roda quando mandado e
use case que anota as chamadas."""

import hashlib
import io
import threading
import time
import zipfile
from collections.abc import Callable
from datetime import datetime
from typing import Self

import requests

from maria_cacau.core.app_info import AppChannel, AppInfo
from maria_cacau.core.background_tasks import BackgroundTasks
from maria_cacau.features.updates.domain.models import ReleaseModel
from tests.support.signing import signed

ASSET_URL = 'https://github.com/Maria-Cacau/Maria-Cacau-App/releases/download/v6.10.0/setup.zip'
MANIFEST_URL = 'https://github.com/Maria-Cacau/Maria-Cacau-App/releases/latest/download/latest.json'


def zip_of(members: dict[str, bytes]) -> bytes:
    """Mock: zip em memória com os membros dados."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def fake_app_info(version: str = '6.9.0', channel: AppChannel = AppChannel.STABLE) -> AppInfo:
    """Mock: origem do executável com a versão e o canal pedidos."""
    return AppInfo(version, channel, 'main', 'abcdef1', None)


def release_for(payload: bytes, version: str = '6.10.0', url: str = ASSET_URL) -> ReleaseModel:
    """Mock: release cujo hash e tamanho batem com `payload`."""
    return ReleaseModel(version, url, hashlib.sha256(payload).hexdigest(), len(payload))


def manifest_of(release: ReleaseModel) -> dict:
    return {'version': release.version, 'url': release.url, 'sha256': release.sha256, 'size': release.size}


def frozen_now(instant: datetime) -> type[datetime]:
    """Spy de `datetime` cujo `now()` devolve sempre `instant` (com fuso)."""

    class FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return instant

    return FrozenDatetime


class FakeResponse:
    """Mock: resposta do `requests`, usável como `with`, que entrega o corpo em pedaços."""

    def __init__(self, json_body: object = None, chunks: list[bytes] | None = None, status: int = 200) -> None:
        self._json = json_body
        self._chunks = chunks or []
        self._status = status

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def raise_for_status(self) -> None:
        if self._status >= 400:
            raise requests.HTTPError(f'HTTP {self._status}')

    def json(self) -> object:
        return self._json

    def iter_content(self, _size: int):
        yield from self._chunks


class FakeServer:
    """Mock: substitui `requests.get`; cada endereço devolve uma resposta pronta ou levanta um erro."""

    def __init__(self) -> None:
        self.routes: dict[str, FakeResponse | Exception | Callable[[], FakeResponse]] = {}
        self.urls: list[str] = []
        self.kwargs: list[dict] = []

    def get(self, url: str, **kwargs: object) -> FakeResponse:
        self.urls.append(url)
        self.kwargs.append(kwargs)
        route = self.routes[url]
        if isinstance(route, Exception):
            raise route
        return route() if callable(route) else route

    def serve_manifest(self, release: ReleaseModel) -> None:
        self.routes[MANIFEST_URL] = FakeResponse(json_body=signed(manifest_of(release)))

    def serve_file(self, release: ReleaseModel, chunks: list[bytes], status: int = 200) -> None:
        self.routes[release.url] = FakeResponse(chunks=chunks, status=status)


class DeferredExecutor:
    """Mock: guarda o trabalho enviado e só roda quando o teste manda."""

    def __init__(self) -> None:
        self.queue: list[tuple[Callable[..., None], tuple]] = []

    def submit(self, function: Callable[..., None], *args: object) -> None:
        self.queue.append((function, args))

    def run_all(self) -> None:
        while self.queue:
            function, args = self.queue.pop(0)
            function(*args)


class UseCaseSpy:
    """Mock: use case que anota as chamadas e devolve ou levanta o que o teste preparou."""

    def __init__(self) -> None:
        self.check_results: list[object] = []
        self.saved_last_check: datetime | None = None
        self.pending_result: object = None
        self.download_error: Exception | None = None
        self.download_progress: list[int] = []
        self.downloads: list[ReleaseModel] = []
        self.clears = 0
        self.cancelled_seen: list[bool] = []

    def last_check(self) -> datetime | None:
        return self.saved_last_check

    def check(self):
        result = self.check_results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    def pending(self):
        if isinstance(self.pending_result, Exception):
            raise self.pending_result
        return self.pending_result

    def download(self, release: ReleaseModel, on_progress: Callable[[int], None],
                 cancelled: Callable[[], bool]) -> None:
        self.downloads.append(release)
        self.cancelled_seen.append(cancelled())
        for received in self.download_progress:
            on_progress(received)
        if self.download_error is not None:
            raise self.download_error

    def clear(self) -> None:
        self.clears += 1


class InstallUseCaseSpy:
    """Mock: use case de instalação que anota cada pedido e levanta o erro que o teste preparou."""

    def __init__(self) -> None:
        self.installs: list[ReleaseModel] = []
        self.error: Exception | None = None

    def execute(self, release: ReleaseModel) -> None:
        self.installs.append(release)
        if self.error is not None:
            raise self.error


class TimerSpy:
    """Mock: substitui `QTimer.singleShot`; guarda a chamada agendada e só a executa quando mandado."""

    def __init__(self) -> None:
        self.scheduled: list[tuple[int, Callable[[], None]]] = []

    def singleShot(self, interval: int, callback: Callable[[], None]) -> None:
        self.scheduled.append((interval, callback))

    def fire(self) -> None:
        _, callback = self.scheduled.pop(0)
        callback()


class BusyTasks:
    """Mock: `BackgroundTasks` real que fica ocupado enquanto `ready` for falso, segurando uma tarefa."""

    def __init__(self) -> None:
        self.tasks = BackgroundTasks()
        self._release: threading.Event | None = None

    @property
    def ready(self) -> bool:
        return self.tasks.is_finished

    @ready.setter
    def ready(self, value: bool) -> None:
        if value:
            self.close()
            return
        if self._release is not None:
            return
        started, release = threading.Event(), threading.Event()
        self._release = release

        def hold() -> None:
            started.set()
            release.wait(timeout=5)

        self.tasks.submit(hold)
        started.wait(timeout=3)

    def close(self) -> None:
        """Libera a tarefa e espera o executor esvaziar; depois disso volta a poder ficar ocupado."""
        if self._release is None:
            return
        self._release.set()
        self._release = None
        while not self.tasks.is_finished:
            time.sleep(0.001)
