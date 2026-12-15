"""Guardas que reprovam o teste no teardown: o app captura exceções nos ViewModels e abre diálogos
modais, então rede indevida ou erro mostrado ao usuário passariam despercebidos (ou travariam o teste).

Os patches são de sessão porque a janela abre dentro do primeiro teste que a pede; o registro é
conferido e esvaziado a cada teste."""

import socket
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from enum import Enum, auto

import pytest
from mc_designsystem.components import DSDialog


class DialogAnswer(Enum):
    CONFIRM = auto()
    CANCEL = auto()


_answers: list[DialogAnswer] = []


def _press(dialog: DSDialog, answer: DialogAnswer) -> None:
    """Aciona o botão real do diálogo: o que cancela, ou o primeiro que não cancela."""
    cancelling = answer is DialogAnswer.CANCEL
    buttons = [
        button for button, action in zip(dialog.buttons, dialog.actions)
        if action.role.cancels is cancelling
    ]
    assert buttons, f"O diálogo {dialog.title!r} não tem botão para {answer.name}"
    buttons[0].click()


@pytest.fixture(scope="session")
def guards() -> Iterator[tuple[list[object], list[tuple]]]:
    connections: list[object] = []
    dialogs: list[tuple] = []
    patch = pytest.MonkeyPatch()

    def refuse_connect(self: socket.socket, address: object) -> None:
        connections.append(address)
        raise OSError(f"Conexão bloqueada no teste: {address!r}")

    def refuse_lookup(host: object, port: object, *args: object, **kwargs: object) -> None:
        connections.append((host, port))
        raise OSError(f"Resolução de nome bloqueada no teste: {host!r}")

    def reject_exec(self: DSDialog):
        message = self.model.message if self.model else ""
        dialogs.append((self.title, message, tuple(b.text() for b in self.buttons), self.objectName()))
        if not _answers:
            return None
        _press(self, _answers[-1])
        return self.chosen

    patch.setattr(socket.socket, "connect", refuse_connect)
    patch.setattr(socket.socket, "connect_ex", refuse_connect)
    patch.setattr(socket, "getaddrinfo", refuse_lookup)
    patch.setattr(DSDialog, "exec", reject_exec)
    yield connections, dialogs
    patch.undo()


@pytest.fixture(autouse=True)
def network_guard(guards: tuple[list[object], list[tuple]]) -> Iterator[None]:
    connections, _ = guards
    yield
    attempts = list(connections)
    connections.clear()
    assert not attempts, f"O app tentou abrir conexão de rede: {attempts}"


@pytest.fixture(autouse=True)
def dialog_guard(guards: tuple[list[object], list[tuple]]) -> Iterator[None]:
    _, dialogs = guards
    yield
    shown = list(dialogs)
    dialogs.clear()
    assert not shown, f"O app abriu diálogo(s): {shown}"


@dataclass
class ShownDialog:
    title: str = ""
    message: str = ""
    buttons: tuple[str, ...] = ()
    identifier: str = ""


@pytest.fixture
def expected_dialog(guards: tuple[list[object], list[tuple]]):
    """Declara que o bloco abre exatamente um diálogo; título e mensagem ficam em `ShownDialog`.
    Sem `answer` o diálogo é fechado sem escolha; com `answer`, o botão correspondente é acionado e o
    app segue como se o usuário o tivesse clicado. Diálogo fora de um bloco declarado continua
    reprovando o teste."""
    _, dialogs = guards

    @contextmanager
    def declare(answer: DialogAnswer | None = None) -> Iterator[ShownDialog]:
        before = len(dialogs)
        shown = ShownDialog()
        if answer is not None:
            _answers.append(answer)
        try:
            yield shown
        except BaseException as error:
            error.add_note(f"Diálogos abertos até a falha: {dialogs[before:]}")
            del dialogs[before:]
            raise
        finally:
            if answer is not None:
                _answers.pop()
        opened = dialogs[before:]
        assert len(opened) == 1, f"Esperado 1 diálogo, abertos {len(opened)}: {opened}"
        shown.title, shown.message, shown.buttons, shown.identifier = opened[0]
        del dialogs[before:]

    return declare
