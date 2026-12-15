"""Os comandos do driver sobre a janela do app: leitura e interação como um usuário faria."""

import tempfile
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from mc_designsystem.components import DSAreaInput, DSDateInput, DSTextInput
from PyQt6.QtCore import QPoint, Qt, QTimer
from PyQt6.QtGui import QImage, QKeySequence, QPainter
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (QApplication, QLineEdit, QPlainTextEdit,
                             QScrollArea, QWidget)

from . import locate
from .describe import describe, read_value
from .files import FileAnswers
from .network import NetworkCommands
from .protocol import Command, DriverError, failure, success
from .recorder import Recorder
from .waiting import DEFAULT_TIMEOUT, Outcome, RequestTracker, Settler

WINDOW_SIZE = (1240, 800)
_KEY_ALIASES = {"enter": "Return", "esc": "Escape", "del": "Delete"}
_DATE_FORMAT = "%d/%m/%Y"
_DATE_SECTIONS = ((6, 4), (3, 2), (0, 2))
Reply = Callable[[dict[str, Any]], None]


def parse_key(text: str) -> tuple[Qt.Key, Qt.KeyboardModifier]:
    """Tecla e modificadores de um texto como `Enter`, `Escape`, `Tab` ou `Ctrl+A`."""
    parts = text.split("+")
    normalized = "+".join(_KEY_ALIASES.get(part.lower(), part) for part in parts)
    sequence = QKeySequence(normalized)
    if sequence.count() != 1 or sequence[0].key() == Qt.Key.Key_unknown:
        raise DriverError(f"Tecla desconhecida: {text!r}. Exemplos: Enter, Escape, Tab, Down, Ctrl+A.")
    combination = sequence[0]
    return combination.key(), combination.keyboardModifiers()


def _editor(widget: QWidget) -> QWidget:
    """Campo de edição de verdade dentro de um componente de entrada, que é quem recebe o teclado."""
    for kind in (QLineEdit, QPlainTextEdit):
        found = widget.findChild(kind)
        if found is not None:
            return found
    return widget


class Driver:
    """Executa os comandos recebidos. Leituras respondem na hora; `click`, `set` e `press` agem num
    `QTimer` de zero segundo, porque o clique pode abrir um diálogo com `exec()` que só volta quando
    o usuário responde, e respondem quando o app assenta, dizendo quantas requests causaram. Os
    comandos de rede são delegados a `NetworkCommands`."""

    def __init__(
        self, window: QWidget, tracker: RequestTracker, settler: Settler, network: NetworkCommands,
        quit_app: Callable[[], None], check_path: Callable[[Path], None] | None = None,
        files: FileAnswers | None = None,
    ) -> None:
        self._window = window
        self._tracker = tracker
        self._settler = settler
        self._network = network
        self._quit_app = quit_app
        self._check_path = check_path
        self._files = files or FileAnswers()
        self._recorder = Recorder(self._screen, Path(tempfile.gettempdir()))
        self._started = time.monotonic()
        self.ready = False

    def handle(self, message: dict[str, Any], reply: Reply) -> None:
        try:
            command = Command(message.get("command"))
        except ValueError:
            reply(failure(f"Comando desconhecido: {message.get('command')!r}."))
            return
        try:
            getattr(self, f"_{command.value}")(message.get("arguments", {}), reply)
        except KeyError as error:
            reply(failure(f"Faltou o argumento {error} no comando {command.value}."))
        except DriverError as error:
            reply(failure(str(error)))

    ## Leitura

    def _status(self, arguments: dict, reply: Reply) -> None:
        dialog = locate.modal_dialog()
        reply(success(
            ready=self.ready,
            window=[self._window.width(), self._window.height()],
            dialog=locate.dialog_title(dialog) if dialog is not None else None,
            pending=self._tracker.pending,
            uptime=round(time.monotonic() - self._started, 1),
        ))

    def _find(self, identifier: str) -> locate.Target:
        """O elemento do identificador; ao errar, sugere entre os ids que o `tree` mostra."""
        root = locate.scope(self._window)
        return locate.find(root, identifier, lambda: [e.id for e in describe(root) if e.id])

    def _tree(self, arguments: dict, reply: Reply) -> None:
        root = locate.scope(self._window)
        if arguments.get("id"):
            root = self._find(arguments["id"]).widget
        reply(success(elements=[element.as_dict() for element in describe(root)]))

    def _read(self, arguments: dict, reply: Reply) -> None:
        identifier = arguments["id"]
        target = self._find(identifier)
        if target.tab is not None:
            value = target.widget.tabText(target.tab)
        else:
            value = read_value(target.widget)
        if value is None:
            value = "\n".join(element.line() for element in describe(target.widget))
        reply(success(id=identifier, value=value))

    def _shot(self, arguments: dict, reply: Reply) -> None:
        path = Path(arguments["path"])
        self._require_folder(path, "tirar o print")
        if arguments.get("id"):
            image = self._find(arguments["id"]).widget.grab().toImage()
        else:
            image = self._screen()
        if not image.save(str(path)):
            raise DriverError(f"Não consegui gravar o print em {path}. Use um arquivo .png ou .jpg.")
        reply(success(path=str(path), size=[image.width(), image.height()]))

    def _require_folder(self, path: Path, purpose: str) -> None:
        if self._check_path is not None:
            self._check_path(path)
        if not path.parent.is_dir():
            raise DriverError(f"A pasta {path.parent} não existe. Crie-a antes de {purpose}.")

    def _screen(self) -> QImage:
        """A janela com o diálogo modal por cima, como o usuário veria."""
        image = self._window.grab().toImage()
        dialog = locate.modal_dialog()
        if dialog is not None:
            painter = QPainter(image)
            painter.drawImage(self._window.mapFromGlobal(dialog.mapToGlobal(QPoint(0, 0))), dialog.grab().toImage())
            painter.end()
        return image

    ## Interação

    def _click(self, arguments: dict, reply: Reply) -> None:
        identifier = arguments["id"]
        target = self._usable(identifier)
        self._act(lambda: self._do_click(target), arguments, reply)

    def _set(self, arguments: dict, reply: Reply) -> None:
        identifier, value = arguments["id"], arguments["value"]
        target = self._usable(identifier)
        widget = target.widget
        if isinstance(widget, DSDateInput):
            try:
                datetime.strptime(value, _DATE_FORMAT)
            except ValueError:
                raise DriverError(f"Data inválida: {value!r}. Use dd/mm/aaaa, por exemplo 07/12/2026.") from None
        elif not isinstance(widget, (DSTextInput, DSAreaInput, QLineEdit)):
            raise DriverError(f"O elemento {identifier!r} ({type(widget).__name__}) não aceita valor. Use click ou press.")
        self._act(lambda: self._do_set(widget, value), arguments, reply)

    def _press(self, arguments: dict, reply: Reply) -> None:
        identifier = arguments["id"]
        key, modifiers = parse_key(arguments["key"])
        target = self._usable(identifier)
        self._act(lambda: QTest.keyClick(_editor(target.widget), key, modifiers), arguments, reply)

    def _wait(self, arguments: dict, reply: Reply) -> None:
        self._act(None, arguments, reply)

    ## Rede

    def _requests(self, arguments: dict, reply: Reply) -> None:
        self._network.requests(arguments, reply)

    def _request(self, arguments: dict, reply: Reply) -> None:
        self._network.request(arguments, reply)

    def _respond(self, arguments: dict, reply: Reply) -> None:
        self._network.respond(arguments, reply)

    def _call(self, arguments: dict, reply: Reply) -> None:
        self._network.call(arguments, reply)

    ## Gravação, janelas de arquivo e área de transferência

    def _record(self, arguments: dict, reply: Reply) -> None:
        action = arguments["action"]
        if action == "start":
            path = Path(arguments["path"])
            self._require_folder(path, "gravar")
            self._recorder.start(path, arguments.get("caption"))
            reply(success(path=str(path)))
        elif action == "caption":
            self._recorder.caption(arguments["text"])
            reply(success())
        elif action == "stop":
            reply(success(**self._recorder.stop()))
        else:
            raise DriverError(f"Ação de gravação desconhecida: {action!r}. Use start, stop ou caption.")

    def _answer_file(self, arguments: dict, reply: Reply) -> None:
        path = arguments.get("path")
        if path is not None and self._check_path is not None:
            self._check_path(Path(path))
        self._files.prepare(path)
        reply(success(path=path))

    def _clipboard(self, arguments: dict, reply: Reply) -> None:
        reply(success(text=QApplication.clipboard().text()))

    def _quit(self, arguments: dict, reply: Reply) -> None:
        reply(success())
        QTimer.singleShot(0, self._quit_app)

    def _usable(self, identifier: str) -> locate.Target:
        target = self._find(identifier)
        locate.require_enabled(target, identifier)
        return target

    def _act(self, action: Callable[[], Any] | None, arguments: dict, reply: Reply) -> None:
        """Responde quando o app assenta. A espera começa antes da ação porque ela pode não voltar
        enquanto um diálogo estiver aberto."""
        answered = False
        result: dict[str, Any] = {}

        def answer(message: dict[str, Any]) -> None:
            nonlocal answered
            if not answered:
                answered = True
                reply(message)

        traffic = self._network.traffic
        mark = traffic.mark()
        self._files.answered.clear()

        def settled(outcome: Outcome) -> None:
            caused = {} if action is None else {"requests": traffic.caused_since(mark)}
            files = [{"kind": item.kind, "path": item.path} for item in self._files.answered]
            answered = {"files": files} if files else {}
            self._recorder.settle()
            answer(success(
                settled=outcome.settled, pending=outcome.pending, dialog=outcome.dialog, **answered,
                **caused, **result,
            ))

        self._settler.wait(float(arguments.get("timeout", DEFAULT_TIMEOUT)), settled, locate.modal_dialog())
        if action is None:
            return

        def run() -> None:
            try:
                result["value"] = action()
            except DriverError as error:
                answer(failure(str(error)))
            except Exception as error:  # noqa: BLE001 - uma exceção num slot do Qt derrubaria o app inteiro.
                answer(failure(f"Falha inesperada: {error!r}"))

        QTimer.singleShot(0, run)

    def _do_click(self, target: locate.Target) -> None:
        widget = target.widget
        self._reveal(widget)
        if target.tab is not None:
            center = widget.tabRect(target.tab).center()
            self._mark(widget, center)
            QTest.mouseClick(widget, Qt.MouseButton.LeftButton, pos=center)
        else:
            self._mark(widget, widget.rect().center())
            QTest.mouseClick(widget, Qt.MouseButton.LeftButton)

    def _do_set(self, widget: QWidget, value: str) -> str:
        editor = _editor(widget)
        self._reveal(widget)
        self._mark(editor, editor.rect().center())
        QTest.mouseClick(editor, Qt.MouseButton.LeftButton)
        if isinstance(widget, DSDateInput):
            return self._type_date(widget, editor, value)
        QTest.keyClick(editor, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
        if value:
            QTest.keyClicks(editor, value)
        else:
            QTest.keyClick(editor, Qt.Key.Key_Delete)
        return read_value(widget)

    def _mark(self, widget: QWidget, local: QPoint) -> None:
        """Marca na gravação o ponto da janela em que o clique vai acontecer."""
        self._recorder.click(self._window.mapFromGlobal(widget.mapToGlobal(local)))

    @staticmethod
    def _type_date(widget: DSDateInput, editor: QWidget, value: str) -> str:
        """Digita a data seção por seção, selecionando cada uma com o teclado: o campo só aceita
        dígitos sobre uma seção selecionada. Começa pelo ano e termina no dia, para o dia não ser
        ajustado ao mês e ao ano que estavam antes."""
        for start, length in _DATE_SECTIONS:
            QTest.keyClick(editor, Qt.Key.Key_Home)
            for _ in range(start):
                QTest.keyClick(editor, Qt.Key.Key_Right)
            for _ in range(length):
                QTest.keyClick(editor, Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier)
            QTest.keyClicks(editor, value[start:start + length])
        shown = read_value(widget)
        if shown != value:
            raise DriverError(f"A data ficou {shown} em vez de {value}: o campo não aceitou. Confira se está dentro do limite do campo.")
        return shown

    @staticmethod
    def _reveal(widget: QWidget) -> None:
        """Rola as áreas de rolagem que contêm o widget até ele aparecer, como o usuário faria."""
        parent = widget.parentWidget()
        while parent is not None:
            if isinstance(parent, QScrollArea) and parent.widget() is not None and parent.widget().isAncestorOf(widget):
                parent.ensureWidgetVisible(widget)
            parent = parent.parentWidget()
