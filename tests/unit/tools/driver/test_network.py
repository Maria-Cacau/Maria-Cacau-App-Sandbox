"""Comandos de rede do driver.

Cenários:
- `requests` lista, limita com `last` e limpa; `request` devolve o detalhe e recusa número inexistente;
- `respond` cadastra a regra com os padrões (uma vez, sem atraso), aceita corpo sem status e atraso sozinho, e recusa
  método, caminho, status e valores inválidos e pedido sem efeito;
- `respond` avisa quando nenhuma rota do backend casa com o caminho, lista as regras e remove uma ou todas;
- `call` responde pelo loop do Qt, sem travar o loop enquanto o backend demora, e aparece em `requests` como do
  driver; falha do backend vira resposta de erro;
- `flask_route_exists` diz se o app tem rota para o método e o caminho.
"""

import threading

import pytest
from flask import Flask
from PyQt6.QtCore import QTimer

from maria_cacau.core.network import HTTPRequest, HTTPResponse
from tests.mocks.network import (FailingClient, GatedClient, RecordingClient,
                                 json_response)
from tools.driver.network import NetworkCommands, flask_route_exists
from tools.driver.protocol import DriverError
from tools.driver.traffic import Traffic


class Replies:
    def __init__(self) -> None:
        self.messages: list[dict] = []

    def __call__(self, message: dict) -> None:
        self.messages.append(message)

    @property
    def data(self) -> dict:
        return self.messages[-1]["data"]


@pytest.fixture
def replies() -> Replies:
    return Replies()


def commands(client=None, route_exists=None) -> NetworkCommands:
    traffic = Traffic(client or RecordingClient(json_response(200, {"a": 1})), HTTPRequest, HTTPResponse)
    return NetworkCommands(traffic, route_exists)


def hit(network: NetworkCommands, path: str = "/orders") -> None:
    network.traffic.execute(HTTPRequest(path=path))


class TestRequestsAndRequest:
    def test_lists_limits_and_clears(self, replies: Replies):
        # Given
        network = commands()
        for _ in range(3):
            hit(network)

        # When
        network.requests({}, replies)
        listed = replies.data["total"]
        network.requests({"last": 1}, replies)
        last = [e["number"] for e in replies.data["entries"]]
        network.requests({"clear": True}, replies)

        # Then
        assert (listed, last, replies.data) == (3, [3], {"cleared": 3})

    def test_negative_last_is_an_error(self, replies: Replies):
        # When / Then
        with pytest.raises(DriverError, match="--last"):
            commands().requests({"last": -1}, replies)

    def test_request_returns_the_detail(self, replies: Replies):
        # Given
        network = commands()
        hit(network)

        # When
        network.request({"number": 1}, replies)

        # Then
        assert replies.data["response"]["body"] == {"a": 1} and replies.data["request"]["params"] == {}

    def test_unknown_request_number_is_an_error_with_what_to_do(self, replies: Replies):
        # When / Then
        with pytest.raises(DriverError, match="Veja os números com: requests"):
            commands().request({"number": 4}, replies)


class TestRespond:
    def test_registers_a_rule_with_the_defaults(self, replies: Replies):
        # Given
        network = commands()

        # When
        network.respond({"method": "get", "path": "/orders", "status": 500}, replies)

        # Then
        rule = replies.data["rule"]
        assert (rule["method"], rule["status"], rule["times"], rule["delay"], rule["no_route"]) == (
            "GET", 500, 1, 0.0, False)

    def test_body_without_status_and_delay_alone_are_accepted(self, replies: Replies):
        # Given
        network = commands()

        # When
        network.respond({"method": "GET", "path": "/a", "body": {"x": 1}}, replies)
        body_rule = replies.data["rule"]
        network.respond({"method": "GET", "path": "/b", "delay": 3}, replies)
        delay_rule = replies.data["rule"]

        # Then
        assert (body_rule["status"], body_rule["body"]) == (200, {"x": 1})
        assert (delay_rule["status"], delay_rule["replaces"], delay_rule["delay"]) == (None, False, 3.0)

    @pytest.mark.parametrize(
        ("arguments", "message"),
        [
            ({"method": "PATCH", "path": "/a", "status": 500}, "Método 'PATCH' desconhecido"),
            ({"method": "GET", "path": "orders", "status": 500}, "precisa começar com /"),
            ({"method": "GET", "path": "/a", "status": 99}, "Status 99 inválido"),
            ({"method": "GET", "path": "/a", "status": 500, "delay": -1}, "não podem ser negativos"),
            ({"method": "GET", "path": "/a", "status": 500, "times": -1}, "não podem ser negativos"),
            ({"method": "GET", "path": "/a"}, "Diga o que fazer"),
        ],
    )
    def test_invalid_rules_are_errors_with_what_to_do(self, replies: Replies, arguments: dict, message: str):
        # When / Then
        with pytest.raises(DriverError, match=message):
            commands().respond(arguments, replies)

    def test_flags_a_path_no_backend_route_matches(self, replies: Replies):
        # Given
        network = commands(route_exists=lambda method, path: path == "/orders/x")

        # When
        network.respond({"method": "GET", "path": "/orders/*", "status": 500}, replies)
        known = replies.data["rule"]["no_route"]
        network.respond({"method": "GET", "path": "/nope", "status": 500}, replies)

        # Then
        assert known is False and replies.data["rule"]["no_route"] is True

    def test_lists_and_clears_rules(self, replies: Replies):
        # Given
        network = commands()
        network.respond({"method": "GET", "path": "/a", "status": 500}, replies)
        network.respond({"method": "GET", "path": "/b", "status": 500}, replies)

        # When
        network.respond({"list": True}, replies)
        listed = [r["number"] for r in replies.data["rules"]]
        network.respond({"clear": 1}, replies)
        one = replies.data["removed"]
        network.respond({"clear": None}, replies)

        # Then
        assert (listed, one, replies.data["removed"]) == ([1, 2], 1, 1)

    def test_clearing_an_unknown_rule_is_an_error(self, replies: Replies):
        # When / Then
        with pytest.raises(DriverError, match="respond --list"):
            commands().respond({"clear": 7}, replies)


class TestCall:
    def test_replies_through_the_qt_loop_and_records_as_driver(self, replies: Replies, qtbot):
        # Given
        network = commands()

        # When
        network.call({"method": "get", "path": "/orders", "params": {"date": "x"}}, replies)
        qtbot.waitUntil(lambda: bool(replies.messages), timeout=3000)

        # Then
        assert replies.data["status"] == 200 and replies.data["origin"] == "driver"
        assert replies.data["response"]["body"] == {"a": 1}
        network.requests({}, replies)
        assert replies.data["entries"][0]["origin"] == "driver"

    def test_does_not_block_the_qt_loop_while_the_backend_is_slow(self, replies: Replies, qtbot):
        # Given
        gated = GatedClient()
        network = commands(gated)
        ticks: list[int] = []
        timer = QTimer()
        timer.timeout.connect(lambda: ticks.append(1))
        timer.start(5)

        # When
        network.call({"method": "GET", "path": "/slow"}, replies)
        assert gated.entered.wait(timeout=3)
        qtbot.waitUntil(lambda: len(ticks) >= 3, timeout=3000)
        waiting_without_reply = not replies.messages
        gated.release()
        qtbot.waitUntil(lambda: bool(replies.messages), timeout=3000)
        timer.stop()

        # Then
        assert waiting_without_reply and replies.messages[-1]["ok"]

    def test_backend_failure_becomes_an_error_reply(self, replies: Replies, qtbot):
        # Given
        network = commands(FailingClient(RuntimeError("boom")))

        # When
        network.call({"method": "GET", "path": "/x"}, replies)
        qtbot.waitUntil(lambda: bool(replies.messages), timeout=3000)

        # Then
        assert not replies.messages[-1]["ok"] and "RuntimeError: boom" in replies.messages[-1]["error"]

    def test_invalid_method_is_an_error(self, replies: Replies):
        # When / Then
        with pytest.raises(DriverError, match="Método"):
            commands().call({"method": "TRACE", "path": "/x"}, replies)

    def test_runs_off_the_calling_thread(self, replies: Replies, qtbot):
        # Given
        threads: list[str] = []

        class Spy(RecordingClient):
            def execute(self, request):
                threads.append(threading.current_thread().name)
                return super().execute(request)

        # When
        network = commands(Spy())
        network.call({"method": "GET", "path": "/x"}, replies)
        qtbot.waitUntil(lambda: bool(replies.messages), timeout=3000)

        # Then
        assert threads and threads[0] != threading.current_thread().name


class TestFlaskRouteExists:
    def test_knows_the_routes_and_methods(self):
        # Given
        app = Flask(__name__)
        app.add_url_rule("/orders/<number>", "order", lambda number: "", methods=["GET"])
        exists = flask_route_exists(app)

        # When / Then
        assert exists("GET", "/orders/12")
        assert not exists("PUT", "/orders/12")
        assert not exists("GET", "/missing")
