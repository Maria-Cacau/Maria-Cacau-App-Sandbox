"""`SettingsController`: erros de certificado e de planilha vão ao log só com o código.

Cenários:
- erro de certificado: aviso ao usuário e evento com o código;
- erro de planilha: botão volta ao normal, aviso e evento com o código;
- o texto técnico do erro (pode ter dado do cliente) nunca vai ao log.

Fora deste arquivo: a montagem da tela (casos de uso) e os diálogos reais (testes de tela).
"""

import pytest

from maria_cacau.core.error import ErrorModel
from maria_cacau.features.auth.domain.events import FeatureEvents as AuthObsEv
from maria_cacau.features.home.sub_features.settings.presentation import (
    controller as controller_module,
)
from maria_cacau.features.home.sub_features.settings.presentation.controller import (
    SettingsController,
)
from maria_cacau.features.sheets.domain.events import FeatureEvents as SheetsObsEv
from tests.mocks.observability import LogSpy, spy_log

_ERROR = ErrorModel(code="DS09", user_message="Falhou.", dev_message="Planilha 'Pedidos da Maria' sem acesso")


class _View:
    def __init__(self) -> None:
        self.busy: list[bool] = []

    def set_busy(self, busy: bool) -> None:
        self.busy.append(busy)


@pytest.fixture
def setup(monkeypatch: pytest.MonkeyPatch) -> tuple[SettingsController, LogSpy, list]:
    popups: list = []
    monkeypatch.setattr(controller_module.DSDialog, "message", lambda parent, model: popups.append(model))
    controller = object.__new__(SettingsController)
    controller.view = _View()
    return controller, spy_log(monkeypatch), popups


class TestSettingsControllerErrors:
    def test_certificate_error_logs_the_code(self, setup: tuple) -> None:
        """O usuário vê o aviso e o log guarda o evento do certificado com o código."""
        # Given
        controller, log, popups = setup

        # When
        controller.handle_auth_error(_ERROR)

        # Then
        assert log.calls == [(AuthObsEv.CERT_ERROR, {"code": "DS09"})]
        assert [p.title for p in popups] == ["Erro DS09"]

    def test_sheet_error_frees_the_screen_and_logs_the_code(self, setup: tuple) -> None:
        """A tela sai do modo ocupado, o usuário vê o aviso e o log guarda o código."""
        # Given
        controller, log, popups = setup

        # When
        controller.handle_sheets_error(_ERROR)

        # Then
        assert log.calls == [(SheetsObsEv.SHEET_ERROR, {"code": "DS09"})]
        assert controller.view.busy == [False]
        assert [p.title for p in popups] == ["Erro DS09"]

    def test_technical_text_never_reaches_the_log(self, setup: tuple) -> None:
        """O texto técnico pode citar nome de planilha ou cliente: fica fora do log."""
        # Given
        controller, log, _ = setup

        # When
        controller.handle_auth_error(_ERROR)
        controller.handle_sheets_error(_ERROR)

        # Then
        assert "Maria" not in repr(log.calls)
