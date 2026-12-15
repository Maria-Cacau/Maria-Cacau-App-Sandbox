"""Os comandos de evidência dentro do app: gravação, janela de arquivo e área de transferência.

Cenários:
- `record` grava a janela enquanto `click` e `set` agem: o clique ganha um quadro com o anel e o estado que assenta
  fica um quadro de 1 s; `stop` devolve os quadros e o destino;
- com a trava do modo real recusando o caminho, `record start` não começa;
- `answer-file` responde a janela de salvar do app, que grava o arquivo de verdade, e a ação diz o que respondeu;
- `answer-file --cancel` faz o app receber o cancelamento;
- com a trava do modo real recusando o caminho, `answer-file` não prepara a resposta;
- `clipboard` devolve o que o app copiou.
"""

import tempfile
from pathlib import Path

import pytest
from PyQt6.QtGui import QImage
from PyQt6.QtWidgets import QApplication, QFileDialog

from maria_cacau.core.network import HTTPRequest, HTTPResponse
from tests.mocks.driver import DriverWindow, RequestSignals
from tests.mocks.network import RecordingClient
from tools.driver import locate
from tools.driver.actions import Driver
from tools.driver.files import FileAnswers
from tools.driver.network import NetworkCommands
from tools.driver.patching import Patches
from tools.driver.protocol import Command, DriverError
from tools.driver.traffic import Traffic
from tools.driver.waiting import RequestTracker, Settler


class Replies:
    def __init__(self) -> None:
        self.messages: list[dict] = []

    def __call__(self, message: dict) -> None:
        self.messages.append(message)

    @property
    def last(self) -> dict:
        return self.messages[-1]


@pytest.fixture
def window(qtbot) -> DriverWindow:
    window = DriverWindow()
    qtbot.addWidget(window)
    window.resize(500, 600)
    window.show()
    return window


@pytest.fixture
def files(patches: Patches) -> FileAnswers:
    answers = FileAnswers()
    answers.install(patches)
    return answers


def make_driver(window: DriverWindow, files: FileAnswers, check_path=None) -> Driver:
    signals = RequestSignals()
    tracker = RequestTracker(signals.started, signals.finished)
    settler = Settler(tracker, locate.modal_dialog, locate.dialog_title)
    network = NetworkCommands(Traffic(RecordingClient(), HTTPRequest, HTTPResponse))
    return Driver(window, tracker, settler, network, lambda: None, check_path, files)


@pytest.fixture
def driver(window: DriverWindow, files: FileAnswers, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Driver:
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(tmp_path))
    return make_driver(window, files)


@pytest.fixture
def replies() -> Replies:
    return Replies()


def send(driver: Driver, replies: Replies, command: Command, qtbot=None, **arguments) -> dict:
    before = len(replies.messages)
    driver.handle({"command": command.value, "arguments": arguments}, replies)
    if qtbot is not None:
        qtbot.waitUntil(lambda: len(replies.messages) > before, timeout=3000)
    return replies.last


class TestRecordCommand:
    def test_records_the_click_with_a_ring_and_the_settled_state_for_one_second(
        self, driver: Driver, replies: Replies, tmp_path: Path, qtbot
    ):
        # Given
        send(driver, replies, Command.RECORD, action="start", path=str(tmp_path / "a.gif"), caption="Consulta")

        # When
        send(driver, replies, Command.CLICK, qtbot, id="screen.query")
        stopped = send(driver, replies, Command.RECORD, action="stop")

        # Then
        data = stopped["data"]
        assert data["path"] == str(tmp_path / "a.gif")
        assert [frame["ms"] for frame in data["frames"]][-2:] == [500, 1000]
        assert QImage(data["frames"][0]["file"]).width() == 500

    def test_the_state_where_the_app_settled_is_kept_even_if_the_window_changes_afterwards(
        self, driver: Driver, window: DriverWindow, replies: Replies, tmp_path: Path, qtbot
    ):
        # Given
        window.button.clicked.connect(lambda: window.name.set_text("feito"))
        send(driver, replies, Command.RECORD, action="start", path=str(tmp_path / "a.gif"))

        # When
        send(driver, replies, Command.CLICK, qtbot, id="screen.query")
        window.name.set_text("outro")
        stopped = send(driver, replies, Command.RECORD, action="stop")

        # Then
        assert [frame["ms"] for frame in stopped["data"]["frames"]][-3:] == [500, 1000, 1000]

    def test_set_also_marks_the_click_on_the_field(self, driver: Driver, replies: Replies, tmp_path: Path, qtbot):
        # Given
        send(driver, replies, Command.RECORD, action="start", path=str(tmp_path / "a.gif"))

        # When
        send(driver, replies, Command.SET, qtbot, id="screen.name", value="Maria")
        stopped = send(driver, replies, Command.RECORD, action="stop")

        # Then
        assert 500 in [frame["ms"] for frame in stopped["data"]["frames"]]

    def test_the_real_mode_guard_blocks_the_start(self, window: DriverWindow, files: FileAnswers, replies: Replies, tmp_path: Path):
        # Given
        def refuse(path: Path) -> None:
            raise DriverError("dentro de um repositório git")

        driver = make_driver(window, files, refuse)

        # When
        reply = send(driver, replies, Command.RECORD, action="start", path=str(tmp_path / "a.gif"))
        status = send(driver, replies, Command.RECORD, action="stop")

        # Then
        assert not reply["ok"] and "repositório git" in reply["error"]
        assert "Nenhuma gravação" in status["error"]

    def test_unknown_action_is_an_error(self, driver: Driver, replies: Replies):
        # When
        reply = send(driver, replies, Command.RECORD, action="pausar")

        # Then
        assert not reply["ok"] and "start, stop ou caption" in reply["error"]


class TestAnswerFileCommand:
    @pytest.fixture
    def saving(self, window: DriverWindow) -> dict:
        """O botão grava o texto no arquivo que a janela de salvar devolver, como o app faz."""
        result: dict = {}

        def save() -> None:
            path, _ = QFileDialog.getSaveFileName(window, "Salvar", "relatorio.txt", "Texto (*.txt)")
            result["path"] = path
            if path:
                Path(path).write_text("30 -> Bombom", encoding="utf-8")

        window.button.clicked.connect(save)
        return result

    def test_the_save_dialog_gets_the_answer_and_the_app_writes_the_file(
        self, driver: Driver, replies: Replies, saving: dict, tmp_path: Path, qtbot
    ):
        # Given
        send(driver, replies, Command.ANSWER_FILE, path=str(tmp_path / "saida.txt"))

        # When
        clicked = send(driver, replies, Command.CLICK, qtbot, id="screen.query")

        # Then
        assert (tmp_path / "saida.txt").read_text(encoding="utf-8") == "30 -> Bombom"
        assert clicked["data"]["files"] == [{"kind": "salvar", "path": str(tmp_path / "saida.txt")}]

    def test_cancel_makes_the_app_receive_an_empty_path(self, driver: Driver, replies: Replies, saving: dict, qtbot):
        # Given
        send(driver, replies, Command.ANSWER_FILE, path=None)

        # When
        clicked = send(driver, replies, Command.CLICK, qtbot, id="screen.query")

        # Then
        assert saving["path"] == "" and clicked["data"]["files"] == [{"kind": "salvar", "path": None}]

    def test_the_action_after_the_one_that_used_the_dialog_reports_no_files(
        self, driver: Driver, replies: Replies, saving: dict, tmp_path: Path, qtbot
    ):
        # Given
        send(driver, replies, Command.ANSWER_FILE, path=str(tmp_path / "saida.txt"))
        send(driver, replies, Command.CLICK, qtbot, id="screen.query")

        # When
        typed = send(driver, replies, Command.SET, qtbot, id="screen.name", value="Maria")

        # Then
        assert "files" not in typed["data"]

    def test_the_real_mode_guard_blocks_the_answer(self, window: DriverWindow, files: FileAnswers, replies: Replies, tmp_path: Path):
        # Given
        def refuse(path: Path) -> None:
            raise DriverError("dentro de um repositório git")

        driver = make_driver(window, files, refuse)

        # When
        reply = send(driver, replies, Command.ANSWER_FILE, path=str(tmp_path / "r.txt"))

        # Then
        assert not reply["ok"] and not files.waiting


class TestClipboardCommand:
    def test_returns_what_the_app_copied(self, driver: Driver, replies: Replies, clipboard: QApplication):
        # Given
        clipboard.setText("Entre 07/12/2026 e 13/12/2026 há 3 pedido(s)")

        # When
        reply = send(driver, replies, Command.CLIPBOARD)

        # Then
        assert reply["data"] == {"text": "Entre 07/12/2026 e 13/12/2026 há 3 pedido(s)"}
