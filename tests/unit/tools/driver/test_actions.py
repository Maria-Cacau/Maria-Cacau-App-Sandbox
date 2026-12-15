"""Comandos do driver sobre a janela, como um usuário faria.

Cenários:
- `click` clica no botão de verdade; recusa desabilitado, invisível e inexistente sem clicar;
- `click` numa aba troca a aba;
- `set` digita no campo de texto (inclusive limpar) e na data seção por seção; recusa data inválida e tipo que não
  aceita valor;
- `press` aperta a tecla no campo (Enter dispara o signal do campo); tecla desconhecida é recusada;
- `read` devolve a tabela inteira, o valor do campo e o texto da aba;
- `tree` lista os elementos, só um elemento com o id, e as marcas;
- `shot` grava a imagem da janela ou de um elemento e recusa pasta inexistente;
- `click` que abre diálogo com `exec()` responde com o diálogo aberto, e o comando seguinte clica nele;
- `click`, `set` e `press` dizem quantas requests do app a ação causou e quais falharam; `wait` não diz;
- os comandos de rede são delegados ao `NetworkCommands`;
- `status` informa janela, pedidos e diálogo; `wait` sem nada pendente assenta; comando desconhecido e argumento
  faltando viram resposta de erro.
"""

from pathlib import Path

import pytest
from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QImage

from maria_cacau.core.network import HTTPRequest, HTTPResponse
from tests.mocks.driver import DriverWindow, RequestSignals
from tests.mocks.network import RecordingClient
from tools.driver import locate
from tools.driver.actions import Driver, parse_key
from tools.driver.network import NetworkCommands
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
def traffic() -> Traffic:
    return Traffic(RecordingClient(), HTTPRequest, HTTPResponse)


@pytest.fixture
def driver(window: DriverWindow, traffic: Traffic) -> Driver:
    signals = RequestSignals()
    tracker = RequestTracker(signals.started, signals.finished)
    settler = Settler(tracker, locate.modal_dialog, locate.dialog_title)
    return Driver(window, tracker, settler, NetworkCommands(traffic), lambda: None)


@pytest.fixture
def replies() -> Replies:
    return Replies()


def send(driver: Driver, replies: Replies, command: Command, qtbot=None, **arguments) -> dict:
    """Envia o comando e espera a resposta."""
    before = len(replies.messages)
    driver.handle({"command": command.value, "arguments": arguments}, replies)
    if qtbot is not None:
        qtbot.waitUntil(lambda: len(replies.messages) > before, timeout=3000)
    return replies.last


class TestDriverRequests:
    def test_action_reports_the_requests_it_caused_and_which_failed(
        self, driver: Driver, window: DriverWindow, traffic: Traffic, replies: Replies, qtbot
    ):
        # Given
        traffic.add_rule("GET", "/second", 500, False, None, 0.0, 1, no_route=False)
        window.button.clicked.connect(lambda: [traffic.execute(HTTPRequest(path=p)) for p in ("/first", "/second")])

        # When
        reply = send(driver, replies, Command.CLICK, qtbot, id="screen.query")

        # Then
        caused = reply["data"]["requests"]
        assert caused["count"] == 2 and [f["path"] for f in caused["failed"]] == ["/second"]

    def test_action_without_requests_says_zero_and_wait_says_nothing(
        self, driver: Driver, replies: Replies, qtbot
    ):
        # When
        clicked = send(driver, replies, Command.CLICK, qtbot, id="screen.query")
        waited = send(driver, replies, Command.WAIT, qtbot)

        # Then
        assert clicked["data"]["requests"] == {"count": 0, "failed": []}
        assert "requests" not in waited["data"]

    def test_network_commands_are_delegated(self, driver: Driver, traffic: Traffic, replies: Replies):
        # Given
        traffic.execute(HTTPRequest(path="/orders"))

        # When
        listed = send(driver, replies, Command.REQUESTS)
        detail = send(driver, replies, Command.REQUEST, number=1)
        rules = send(driver, replies, Command.RESPOND, list=True)

        # Then
        assert listed["data"]["total"] == 1 and detail["data"]["path"] == "/orders" and rules["data"] == {"rules": []}

    def test_a_network_error_is_a_reply_of_failure(self, driver: Driver, replies: Replies):
        # When
        reply = send(driver, replies, Command.REQUEST, number=9)

        # Then
        assert not reply["ok"] and "requests" in reply["error"]


class TestDriverClick:
    def test_clicks_the_real_button(self, driver: Driver, window: DriverWindow, replies: Replies, qtbot):
        # When
        reply = send(driver, replies, Command.CLICK, qtbot, id="screen.query")

        # Then
        assert reply["ok"] and reply["data"]["settled"]
        assert window.events == ["query"]

    @pytest.mark.parametrize(
        ("identifier", "message"),
        [("screen.save", "desabilitado"), ("screen.hidden", "não está visível"), ("screen.nope", "Não existe")],
    )
    def test_refuses_without_clicking(
        self, driver: Driver, window: DriverWindow, replies: Replies, identifier: str, message: str
    ):
        # When
        reply = send(driver, replies, Command.CLICK, id=identifier)

        # Then
        assert not reply["ok"] and message in reply["error"]
        assert window.events == []

    def test_clicking_a_tab_changes_it(self, driver: Driver, window: DriverWindow, replies: Replies, qtbot):
        # When
        send(driver, replies, Command.CLICK, qtbot, id="screen.tabs.option.second")

        # Then
        assert window.events == ["tab:second"]
        assert window.tabs.current_key == "second"

    def test_click_that_opens_a_dialog_answers_and_the_next_command_clicks_it(
        self, driver: Driver, window: DriverWindow, replies: Replies, qtbot
    ):
        # Given
        seen: dict = {}

        def next_command(message: dict) -> None:
            """Chega como o pedido seguinte do cliente: pelo loop aninhado que o `exec()` do diálogo abriu."""
            seen["opened"] = message
            seen["tree"] = [e["id"] for e in send(driver, Replies(), Command.TREE)["data"]["elements"]]
            QTimer.singleShot(0, lambda: driver.handle(
                {"command": "click", "arguments": {"id": "dialog.action.destructive"}}, replies
            ))

        # When
        driver.handle({"command": "click", "arguments": {"id": "screen.clear"}}, next_command)
        qtbot.waitUntil(lambda: window.events == ["confirmed"], timeout=3000)

        # Then
        assert seen["opened"]["data"]["dialog"] == "Limpar tudo"
        assert {"dialog", "dialog.action.destructive", "dialog.action.cancel"} <= set(seen["tree"])
        assert "screen.query" not in seen["tree"]


class TestDriverSet:
    def test_types_text_and_clears_it(self, driver: Driver, window: DriverWindow, replies: Replies, qtbot):
        # When
        typed = send(driver, replies, Command.SET, qtbot, id="screen.name", value="Maria Cacau")
        cleared = send(driver, replies, Command.SET, qtbot, id="screen.name", value="")

        # Then
        assert typed["data"]["value"] == "Maria Cacau"
        assert cleared["data"]["value"] == "" and window.name.text == ""

    def test_replaces_the_previous_text(self, driver: Driver, window: DriverWindow, replies: Replies, qtbot):
        # Given
        window.name.set_text("antigo")

        # When
        send(driver, replies, Command.SET, qtbot, id="screen.name", value="novo")

        # Then
        assert window.name.text == "novo"

    @pytest.mark.parametrize("value", ["07/12/2026", "31/01/2027", "29/02/2028", "01/01/2026"])
    def test_types_a_date_section_by_section(
        self, driver: Driver, window: DriverWindow, replies: Replies, qtbot, value: str
    ):
        # When
        reply = send(driver, replies, Command.SET, qtbot, id="screen.day", value=value)

        # Then
        assert reply["data"]["value"] == value
        assert window.day.date.strftime("%d/%m/%Y") == value

    @pytest.mark.parametrize("value", ["31/02/2026", "2026-12-07", "abc", ""])
    def test_refuses_an_invalid_date(self, driver: Driver, window: DriverWindow, replies: Replies, value: str):
        # When
        reply = send(driver, replies, Command.SET, id="screen.day", value=value)

        # Then
        assert not reply["ok"] and "dd/mm/aaaa" in reply["error"]
        assert window.day.date.strftime("%d/%m/%Y") == "13/12/2026"

    def test_refuses_a_value_for_what_does_not_take_one(self, driver: Driver, replies: Replies):
        # When
        reply = send(driver, replies, Command.SET, id="screen.query", value="x")

        # Then
        assert not reply["ok"] and "não aceita valor" in reply["error"]


class TestDriverPress:
    def test_enter_in_the_field_fires_its_signal(self, driver: Driver, window: DriverWindow, replies: Replies, qtbot):
        # When
        reply = send(driver, replies, Command.PRESS, qtbot, id="screen.name", key="Enter")

        # Then
        assert reply["ok"] and window.events == ["enter"]

    def test_unknown_key_is_refused(self, driver: Driver, replies: Replies):
        # When
        reply = send(driver, replies, Command.PRESS, id="screen.name", key="Foo")

        # Then
        assert not reply["ok"] and "Tecla desconhecida" in reply["error"]

    @pytest.mark.parametrize("text", ["Enter", "Return", "esc", "Tab", "Ctrl+A", "Down"])
    def test_parse_key_accepts_common_names(self, text: str):
        # When
        key, _ = parse_key(text)

        # Then
        assert key != 0

    def test_parse_key_rejects_nonsense(self):
        # When / Then
        with pytest.raises(DriverError):
            parse_key("Ctrl+")


class TestDriverRead:
    def test_read_table_field_and_tab(self, driver: Driver, window: DriverWindow, replies: Replies):
        # When / Then
        table = send(driver, replies, Command.READ, id="screen.table")["data"]["value"]
        assert table == "Produto\tTotal\nBombom\t30 un\nTrufa\t25 un"
        assert send(driver, replies, Command.READ, id="screen.day")["data"]["value"] == "13/12/2026"
        assert send(driver, replies, Command.READ, id="screen.tabs.option.second")["data"]["value"] == "Segunda"

    def test_read_a_missing_id_suggests_similar(self, driver: Driver, replies: Replies):
        # When
        reply = send(driver, replies, Command.READ, id="screen.tabel")

        # Then
        assert not reply["ok"] and "screen.table" in reply["error"]


class TestDriverTree:
    def test_tree_lists_and_filters_by_id(self, driver: Driver, replies: Replies):
        # When
        everything = send(driver, replies, Command.TREE)["data"]["elements"]
        only_table = send(driver, replies, Command.TREE, id="screen.table")["data"]["elements"]

        # Then
        assert {"screen.query", "screen.name", "screen.day"} <= {e["id"] for e in everything}
        assert only_table[0]["id"] == "screen.table"
        assert len(only_table) < len(everything)


class TestDriverShot:
    def test_saves_window_and_element_images(self, driver: Driver, replies: Replies, tmp_path: Path):
        # When
        window_shot = send(driver, replies, Command.SHOT, path=str(tmp_path / "janela.png"))
        element_shot = send(driver, replies, Command.SHOT, path=str(tmp_path / "tabela.png"), id="screen.table")

        # Then
        assert window_shot["data"]["size"] == [500, 600]
        assert not QImage(str(tmp_path / "janela.png")).isNull()
        assert element_shot["data"]["size"][0] < 500

    def test_missing_folder_is_refused(self, driver: Driver, replies: Replies, tmp_path: Path):
        # When
        reply = send(driver, replies, Command.SHOT, path=str(tmp_path / "nao" / "existe.png"))

        # Then
        assert not reply["ok"] and "não existe" in reply["error"]


class TestDriverStatusAndWait:
    def test_status_reports_window_pending_and_dialog(self, driver: Driver, replies: Replies):
        # When
        data = send(driver, replies, Command.STATUS)["data"]

        # Then
        assert data["window"] == [500, 600] and data["pending"] == 0 and data["dialog"] is None

    def test_wait_settles_when_nothing_is_pending(self, driver: Driver, replies: Replies, qtbot):
        # When
        reply = send(driver, replies, Command.WAIT, qtbot, timeout=2)

        # Then
        assert reply["data"] == {"settled": True, "pending": 0, "dialog": None}

    def test_unknown_command_and_missing_argument_are_errors(self, driver: Driver, replies: Replies):
        # When
        unknown = send(driver, replies, Command.STATUS) and (driver.handle({"command": "voar"}, replies), replies.last)[1]
        missing = send(driver, replies, Command.CLICK)

        # Then
        assert "Comando desconhecido" in unknown["error"]
        assert "Faltou o argumento" in missing["error"]
