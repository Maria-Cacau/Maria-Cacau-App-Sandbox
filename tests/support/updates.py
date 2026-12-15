"""Fronteiras da atualização que o teste controla: o repositório de releases (rede), o instalador, o
fechamento do app e a consulta que o app deixa em andamento.

Só essas bordas são trocadas. O disco, o hash, o zip, o caso de uso, o viewmodel e os widgets rodam
de verdade; o download pausa num ponto exato por `threading.Event`, nunca por espera de tempo."""

import hashlib
import io
import random
import threading
import time
import zipfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Self

import pytest
import requests

from maria_cacau.core.app_info import AppChannel, AppInfo
from maria_cacau.features.updates.constants import (ASSET_URL_PREFIX,
                                                    MANIFEST_URL)
from maria_cacau.features.updates.data import data_source as data_source_module
from maria_cacau.features.updates.data import signature as signature_module
from maria_cacau.features.updates.domain.use_cases import InstallUpdateUseCase
from maria_cacau.features.updates.presentation import \
    controller as controller_module
from maria_cacau.testing._sheets import _FakeWorksheet
from tests.support.signing import TEST_PUBLIC_KEY, signed

PRODUCTION = AppInfo("1.4.0", AppChannel.STABLE, "main", "a1b2c3d", datetime(2026, 12, 1, 10, 0))
DEVELOPMENT = AppInfo("1.4.0", AppChannel.DEV, "feature/updates", "9f8e7d6", datetime(2026, 12, 10, 18, 30))

_INSTALLER_SIZE = 2_000_000
_CHUNK = 500_000
_GAP_BETWEEN_PROGRESS = 0.12  # o app só publica o progresso a cada 100 ms
_GATE_TIMEOUT = 10
_MARKER = b"MC-INSTALLER "


def _installer_payload(version: str) -> bytes:
    """Zip pequeno com um único `.exe`; o conteúdo carrega a versão para o teste saber qual rodou."""
    body = _MARKER + version.encode() + b"\n" + random.Random(version).randbytes(_INSTALLER_SIZE)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        archive.writestr("Maria-Cacau-Setup.exe", body)
    return buffer.getvalue()


class _Response:
    def __init__(self, source: "ReleaseSource", body: bytes | dict) -> None:
        self._source = source
        self._body = body

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        assert isinstance(self._body, dict)
        return self._body

    def iter_content(self, _chunk_size: int) -> Iterator[bytes]:
        assert isinstance(self._body, bytes)
        return self._source._stream(self._body)


class ReleaseSource:
    """Repositório de releases em memória no lugar de `requests.get`."""

    def __init__(self) -> None:
        self.offline = False
        self.downloads = 0
        self.checks = 0
        self._version: str | None = None
        self._payloads: dict[str, bytes] = {}
        self._tampered: set[str] = set()
        self._fail_after: int | None = None
        self._pause_after: int | None = None
        self._reached = threading.Event()
        self._resume = threading.Event()
        self._after_pause = False
        self._check_gate: threading.Event | None = None
        self._check_reached = threading.Event()

    ## Preparação

    def publish(self, version: str) -> None:
        """Torna `version` a última release publicada."""
        self._payloads.setdefault(version, _installer_payload(version))
        self._version = version

    def tamper(self) -> None:
        """O arquivo servido tem o mesmo tamanho, mas não é o que o manifesto promete."""
        assert self._version is not None
        self._tampered.add(self._version)

    def hold_check(self) -> None:
        """A próxima consulta ao manifesto fica esperando até `release_check`."""
        self._check_reached = threading.Event()
        self._check_gate = threading.Event()

    def release_check(self) -> None:
        if self._check_gate is not None:
            self._check_gate.set()
            self._check_gate = None

    @property
    def check_held(self) -> bool:
        return self._check_reached.is_set() and self._check_gate is not None

    def go_offline(self) -> None:
        self.offline = True

    def go_online(self) -> None:
        self.offline = False

    def fail_download_after(self, chunks: int | None) -> None:
        """A conexão cai depois de entregar `chunks` pedaços; `None` desliga a falha."""
        self._fail_after = chunks

    def pause_download_after(self, chunks: int) -> None:
        """O download para depois de `chunks` pedaços entregues, até `resume`."""
        self._pause_after = chunks
        self._reached = threading.Event()
        self._resume = threading.Event()
        self._after_pause = False

    def resume(self, pause_again_after: int | None = None) -> None:
        """Libera o ponto parado; com `pause_again_after`, para de novo depois desse total de pedaços."""
        released = self._resume
        self._pause_after = pause_again_after
        if pause_again_after is not None:
            self._reached = threading.Event()
            self._resume = threading.Event()
        released.set()

    ## Leitura

    @property
    def is_paused(self) -> bool:
        return self._reached.is_set() and not self._resume.is_set()

    @property
    def manifest(self) -> dict:
        assert self._version is not None, "Nenhuma release publicada"
        payload = self._payloads[self._version]
        return signed({
            "version": self._version,
            "url": f"{ASSET_URL_PREFIX}v{self._version}/Maria-Cacau-Setup.zip",
            "sha256": hashlib.sha256(payload).hexdigest(),
            "size": len(payload),
        })

    ## Substituto de `requests.get`

    def get(self, url: str, **_kwargs: object) -> _Response:
        if self.offline:
            raise requests.exceptions.ConnectionError("sem internet")
        if url == MANIFEST_URL:
            self.checks += 1
            gate = self._check_gate
            if gate is not None:
                self._check_reached.set()
                assert gate.wait(_GATE_TIMEOUT), "O teste não liberou a verificação"
            return _Response(self, self.manifest)
        assert url.startswith(ASSET_URL_PREFIX), f"URL inesperada: {url}"
        self.downloads += 1
        version = url.removeprefix(ASSET_URL_PREFIX).split("/")[0].removeprefix("v")
        payload = self._payloads[version]
        if version in self._tampered:
            payload = bytes([payload[0] ^ 0xFF]) + payload[1:]
        return _Response(self, payload)

    def _stream(self, payload: bytes) -> Iterator[bytes]:
        last = 0.0
        for delivered, start in enumerate(range(0, len(payload), _CHUNK)):
            if self._fail_after is not None and delivered >= self._fail_after:
                raise requests.exceptions.ConnectionError("a conexão caiu")
            if delivered == self._pause_after:
                reached, resume = self._reached, self._resume
                reached.set()
                assert resume.wait(_GATE_TIMEOUT), "O teste não liberou o download pausado"
                self._after_pause = True
            if self._after_pause:
                wait = _GAP_BETWEEN_PROGRESS - (time.monotonic() - last)
                if wait > 0:
                    threading.Event().wait(wait)
            yield payload[start:start + _CHUNK]
            last = time.monotonic()

    def release_everything(self) -> None:
        self._pause_after = None
        self._fail_after = None
        self._resume.set()
        self.release_check()


@dataclass(frozen=True)
class Launch:
    path_name: str
    version: str


class Installer:
    """O instalador e o fechamento do app no lugar das versões reais: só anotam a chamada."""

    def __init__(self) -> None:
        self.launches: list[Launch] = []
        self.quits = 0

    def launch(self, path: Path) -> None:
        content = path.read_bytes()
        assert content.startswith(_MARKER), "O arquivo extraído não é o instalador do zip"
        version = content[len(_MARKER):].split(b"\n", 1)[0].decode()
        self.launches.append(Launch(path.name, version))

    def quit(self) -> None:
        self.quits += 1


class QueryGate:
    """Segura a leitura da planilha: a consulta que a usa fica em andamento até `release`."""

    def __init__(self) -> None:
        self.entered = threading.Event()
        self._release = threading.Event()

    def release(self) -> None:
        self._release.set()

    def block(self, original: Callable) -> Callable:
        def gated(worksheet: object, *args: object, **kwargs: object):
            self.entered.set()
            assert self._release.wait(_GATE_TIMEOUT), "O teste não liberou a consulta"
            return original(worksheet, *args, **kwargs)

        return gated


@pytest.fixture
def release_source(monkeypatch: pytest.MonkeyPatch) -> Iterator[ReleaseSource]:
    source = ReleaseSource()
    monkeypatch.setattr(signature_module, "PUBLIC_KEYS", (TEST_PUBLIC_KEY,))
    monkeypatch.setattr(data_source_module, "requests", SimpleNamespace(get=source.get))
    yield source
    source.release_everything()


@pytest.fixture
def installer(monkeypatch: pytest.MonkeyPatch, qtbot) -> Iterator[Installer]:
    double = Installer()
    monkeypatch.setattr(InstallUpdateUseCase, "_launch", lambda use_case, path: (double.launch(path), use_case.pending.discard()))
    monkeypatch.setattr(controller_module, "QApplication", SimpleNamespace(quit=double.quit))
    yield double
    if double.launches:
        qtbot.waitUntil(lambda: double.quits > 0, timeout=5_000)


@pytest.fixture
def busy_query(monkeypatch: pytest.MonkeyPatch) -> Iterator[QueryGate]:
    gate = QueryGate()
    for name in ("row_values", "col_values", "batch_get"):
        monkeypatch.setattr(_FakeWorksheet, name, gate.block(getattr(_FakeWorksheet, name)))
    yield gate
    gate.release()
