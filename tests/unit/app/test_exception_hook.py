"""`handle_uncaught`: exceção não tratada vira registro no log e aviso, sem derrubar o app.

Cenários:
- exceção comum: log com código E001, tipo e local, sem a mensagem; aviso do erro inesperado;
- a mensagem da exceção (pode ter dado do cliente) nunca vai ao log;
- falha ao mostrar o aviso não levanta;
- com o aviso aberto, nova exceção só entra no log (um aviso por vez);
- sem aplicação ou com o app fechando: só o log;
- interrupção do usuário (KeyboardInterrupt) segue o tratamento padrão do Python, sem aviso;
- `install` troca o `sys.excepthook`.

Fora deste arquivo: o texto do aviso (erros do core) e o diálogo real (testes de tela).
"""

import sys
from types import SimpleNamespace

import pytest

from maria_cacau.app import exception_hook
from maria_cacau.core.observability import AppEvent
from tests.mocks.observability import LogSpy, spy_log


def _raised(error: BaseException) -> tuple[type[BaseException], BaseException, object]:
    try:
        raise error
    except BaseException as caught:  # noqa: BLE001
        return type(caught), caught, caught.__traceback__


def _app(monkeypatch: pytest.MonkeyPatch, running: bool = True, closing: bool = False) -> None:
    """Troca a aplicação Qt vista pelo hook: a de verdade é do pytest-qt e não pode ser alterada."""
    monkeypatch.setattr(exception_hook, "QApplication", SimpleNamespace(
        instance=lambda: object() if running else None, activeWindow=lambda: None,
    ))
    monkeypatch.setattr(exception_hook, "QCoreApplication", SimpleNamespace(closingDown=lambda: closing))


@pytest.fixture
def log(monkeypatch: pytest.MonkeyPatch) -> LogSpy:
    return spy_log(monkeypatch)


@pytest.fixture
def popups(monkeypatch: pytest.MonkeyPatch) -> list:
    shown: list = []
    _app(monkeypatch)
    monkeypatch.setattr(exception_hook.DSDialog, "message", lambda parent, model: shown.append(model))
    return shown


class TestHandleUncaught:
    def test_logs_the_error_code_type_and_place_and_warns_the_user(self, log: LogSpy, popups: list) -> None:
        """O log leva E001, o tipo e onde foi; o usuário vê o erro inesperado."""
        # Given
        exc_type, exc, tb = _raised(ValueError("falhou"))

        # When
        exception_hook.handle_uncaught(exc_type, exc, tb)

        # Then
        assert log.events == [AppEvent.ERROR]
        extra = log.calls[0][1]
        assert (extra["code"], extra["error"]) == ("E001", "ValueError")
        assert extra["where"].startswith("test_exception_hook.py:") and extra["where"].endswith(":_raised")
        assert [p.title for p in popups] == ["Erro E001"]

    def test_exception_message_never_reaches_the_log(self, log: LogSpy, popups: list) -> None:
        """A mensagem pode ter nome ou telefone de cliente: fica fora do log."""
        # Given
        exc_type, exc, tb = _raised(KeyError("Maria da Silva 11999990000"))

        # When
        exception_hook.handle_uncaught(exc_type, exc, tb)

        # Then
        assert "Maria" not in repr(log.calls) and "1199999" not in repr(log.calls)

    def test_failure_showing_the_dialog_does_not_raise(
        self, log: LogSpy, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Se o próprio aviso falha, o app segue de pé."""
        # Given
        def broken(parent: object, model: object) -> None:
            raise RuntimeError("sem tela")

        _app(monkeypatch)
        monkeypatch.setattr(exception_hook.DSDialog, "message", broken)
        exc_type, exc, tb = _raised(ValueError("falhou"))

        # When
        exception_hook.handle_uncaught(exc_type, exc, tb)

        # Then
        assert log.events == [AppEvent.ERROR]

    def test_keyboard_interrupt_uses_the_default_hook(
        self, log: LogSpy, popups: list, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Ctrl+C não é erro do app: nada no log, nenhum aviso."""
        # Given
        default_calls: list = []
        monkeypatch.setattr(sys, "__excepthook__", lambda *args: default_calls.append(args))
        exc_type, exc, tb = _raised(KeyboardInterrupt())

        # When
        exception_hook.handle_uncaught(exc_type, exc, tb)

        # Then
        assert len(default_calls) == 1
        assert (log.calls, popups) == ([], [])

    def test_exception_while_the_dialog_is_open_is_only_logged(
        self, log: LogSpy, popups: list, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """O diálogo roda um loop de eventos: nova exceção dentro dele não abre outro aviso."""
        # Given
        def reentrant(parent: object, model: object) -> None:
            popups.append(model)
            exception_hook.handle_uncaught(*_raised(KeyError("outra")))

        monkeypatch.setattr(exception_hook.DSDialog, "message", reentrant)

        # When
        exception_hook.handle_uncaught(*_raised(ValueError("primeira")))

        # Then
        assert [extra["error"] for _, extra in log.calls] == ["ValueError", "KeyError"]
        assert len(popups) == 1
        assert exception_hook._state['dialog_open'] is False

    def test_without_application_only_logs(
        self, log: LogSpy, popups: list, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Antes de existir a aplicação não há onde mostrar o aviso."""
        # Given
        _app(monkeypatch, running=False)

        # When
        exception_hook.handle_uncaught(*_raised(ValueError("falhou")))

        # Then
        assert (log.events, popups) == ([AppEvent.ERROR], [])

    def test_while_the_app_is_closing_only_logs(
        self, log: LogSpy, popups: list, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Fechando o app, diálogo novo só atrapalha."""
        # Given
        _app(monkeypatch, closing=True)

        # When
        exception_hook.handle_uncaught(*_raised(ValueError("falhou")))

        # Then
        assert (log.events, popups) == ([AppEvent.ERROR], [])


class TestInstall:
    def test_install_replaces_the_system_hook(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Depois de instalar, o hook do Python é o do app."""
        # Given
        monkeypatch.setattr(sys, "excepthook", sys.__excepthook__)

        # When
        exception_hook.install()

        # Then
        assert sys.excepthook is exception_hook.handle_uncaught
