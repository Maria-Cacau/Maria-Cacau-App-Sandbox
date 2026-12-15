"""`UpdatesController.handle_install_not_applied`: o aviso de instalação não aplicada.

Cenários:
- janela principal visível: o aviso abre na hora, com o código do erro;
- janela ainda escondida: nada abre; o aviso é reagendado e abre quando ela aparece.

Fora deste arquivo: quando o erro é emitido (viewmodel) e o diálogo real (testes de tela).
"""

import pytest

from maria_cacau.features.updates.domain.errors import InstallNotAppliedError
from maria_cacau.features.updates.presentation import \
    controller as controller_module
from maria_cacau.features.updates.presentation.controller import \
    UpdatesController
from tests.mocks.updates import TimerSpy


class _Window:
    def __init__(self, visible: bool) -> None:
        self.visible = visible

    def isVisible(self) -> bool:
        return self.visible


class _Footer:
    def __init__(self, window: _Window) -> None:
        self._window = window

    def window(self) -> _Window:
        return self._window


@pytest.fixture
def popups(monkeypatch: pytest.MonkeyPatch) -> list:
    shown: list = []
    monkeypatch.setattr(controller_module.DSDialog, 'message', lambda parent, model: shown.append(model))
    return shown


def _controller(window: _Window) -> UpdatesController:
    controller = object.__new__(UpdatesController)
    controller.footer = _Footer(window)
    return controller


class TestUpdatesControllerInstallNotApplied:
    def test_visible_window_shows_the_error_at_once(self, popups: list) -> None:
        """Com a janela na tela o usuário vê o código do erro."""
        # Given
        controller = _controller(_Window(True))

        # When
        controller.handle_install_not_applied(InstallNotAppliedError('6.9.0'))

        # Then
        assert [p.title for p in popups] == ['Erro UPD001']

    def test_hidden_window_defers_until_it_is_shown(
        self, popups: list, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Janela escondida: nada abre; ao aparecer, o aviso abre uma vez."""
        # Given
        timer = TimerSpy()
        monkeypatch.setattr(controller_module, 'QTimer', timer)
        window = _Window(False)
        controller = _controller(window)

        # When
        controller.handle_install_not_applied(InstallNotAppliedError('6.9.0'))
        assert popups == [] and len(timer.scheduled) == 1
        window.visible = True
        timer.fire()

        # Then
        assert [p.title for p in popups] == ['Erro UPD001']
        assert timer.scheduled == []
