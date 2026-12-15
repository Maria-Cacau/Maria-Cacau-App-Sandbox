"""Janela principal do app, aberta uma única vez por execução: o barramento, a sessão e os signals
das features são globais do processo."""

from collections.abc import Iterator

import pytest
from PyQt6.QtTest import QSignalSpy
from PyQt6.QtWidgets import QApplication

_INIT_TIMEOUT_MS = 10_000


def find_main_window():
    from maria_cacau.app.window import MainWindow

    windows = [w for w in QApplication.topLevelWidgets() if isinstance(w, MainWindow)]
    assert len(windows) == 1, f"Esperada 1 MainWindow, encontradas {len(windows)}"
    return windows[0]


@pytest.fixture(scope="session")
def main_window(qapp: QApplication, guards: object) -> Iterator[object]:
    from maria_cacau.app import AppCoordinator
    from maria_cacau.core.bus import bus
    from maria_cacau.core.session import session

    init_finished = QSignalSpy(bus.app_init_finished)
    coordinator = AppCoordinator(qapp)
    coordinator.launch()
    assert len(init_finished) or init_finished.wait(_INIT_TIMEOUT_MS), (
        "app_init_finished não foi emitido"
    )
    assert session.is_authenticated, "A inicialização do app falhou: sessão não autenticada"

    window = find_main_window()
    yield window
    window.close()


def reopen_app(qtbot) -> None:
    """Reabre o app no mesmo processo: zera a sessão e roda a inicialização de verdade sobre o que
    está guardado. A tela de Configurações precisa já ter sido criada."""
    from maria_cacau.core.bus import bus
    from maria_cacau.core.session import AppSession, session
    from maria_cacau.features import AppInitUseCase
    from maria_cacau.features.home.sub_features.settings.domain.signals import \
        signals

    vars(session).update(vars(AppSession()))
    AppInitUseCase().initialize()
    with qtbot.waitSignal(signals.screen_loaded, timeout=_INIT_TIMEOUT_MS):
        bus.app_init_finished.emit()


def open_app_with(qtbot, *, certificate: bool = True, sheet: bool = True) -> None:
    """Abre o app como num processo novo sobre o estado guardado dado: o backend começa sem
    credencial nem planilha e a inicialização de verdade o reconstrói a partir do que há guardado."""
    from maria_cacau.core.environment import DATA_DIR
    from maria_cacau.core.storage import (CacheStorage, SecurityStorage,
                                          StorageKey)
    from maria_cacau.features.auth.data.apis import DisconnectAuthAPI
    from maria_cacau.features.sheets.data.apis import RemoveSheetAPI

    DisconnectAuthAPI().call()
    RemoveSheetAPI().call()
    cache = CacheStorage(DATA_DIR)
    if not certificate:
        SecurityStorage().delete(StorageKey.GOOGLE_CREDENTIALS)
        cache.delete(StorageKey.GOOGLE_CREDENTIALS_FILE)
    if not sheet:
        cache.delete(StorageKey.SHEETS)
        cache.delete(StorageKey.ACTIVE_SHEET)
    reopen_app(qtbot)


def restore_standard_state(qtbot) -> None:
    """Devolve o app ao estado inicial do ambiente de teste: armazenamento semeado, sessão, backend e
    barra de status reinicializados pelo mesmo caminho de abertura."""
    from maria_cacau.core.environment import DATA_DIR
    from maria_cacau.core.storage import (CacheStorage, SecurityStorage,
                                          StorageKey)
    from maria_cacau.testing import seed_storage

    SecurityStorage().delete(StorageKey.META_ACCESS_TOKEN)
    cache = CacheStorage(DATA_DIR)
    cache.delete(StorageKey.GOOGLE_CREDENTIALS_FILE)
    cache.delete(StorageKey.META_SETTINGS)
    seed_storage()
    reopen_app(qtbot)
