"""Comandos de rede do driver: `requests`, `request`, `respond` e `call`.

Valida os argumentos e fala com o `Traffic`; a mascara de segredos já foi aplicada no que ele guarda."""

import threading
from collections.abc import Callable
from typing import Any

from PyQt6.QtCore import QObject, pyqtSignal

from .protocol import DriverError, failure, success
from .traffic import Traffic

METHODS = ("GET", "POST", "PUT", "DELETE")
Reply = Callable[[dict[str, Any]], None]
RouteExists = Callable[[str, str], bool]


def _method(value: str) -> str:
    method = str(value).upper()
    if method not in METHODS:
        raise DriverError(f"Método {value!r} desconhecido. Use um de: {', '.join(METHODS)}.")
    return method


def _path(value: str) -> str:
    if not str(value).startswith("/"):
        raise DriverError(f"O caminho {value!r} precisa começar com /, por exemplo /orders/day.")
    return str(value)


def flask_route_exists(flask_app: Any) -> RouteExists:
    """Função que diz se o app Flask tem rota para o método e o caminho; serve para avisar de regra que
    nunca casaria com nada."""
    from werkzeug.exceptions import HTTPException

    adapter = flask_app.url_map.bind("localhost")

    def exists(method: str, path: str) -> bool:
        try:
            adapter.match(path, method=method)
        except HTTPException:
            return False
        return True

    return exists


class NetworkCommands(QObject):
    """Os comandos de rede do driver. `call` roda numa thread própria e responde pelo loop do Qt, para
    nunca travar o app nem a espera de assentar."""

    _called = pyqtSignal(object, object)

    def __init__(self, traffic: Traffic, route_exists: RouteExists | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.traffic = traffic
        self._route_exists = route_exists
        self._called.connect(self._deliver)

    def requests(self, arguments: dict, reply: Reply) -> None:
        if arguments.get("clear"):
            reply(success(cleared=self.traffic.clear()))
            return
        last = arguments.get("last")
        if last is not None and int(last) < 0:
            raise DriverError("--last precisa ser zero ou mais, por exemplo --last 5.")
        reply(success(**self.traffic.summaries(None if last is None else int(last))))

    def request(self, arguments: dict, reply: Reply) -> None:
        try:
            reply(success(**self.traffic.detail(int(arguments["number"]))))
        except KeyError as error:
            raise DriverError(error.args[0]) from None

    def respond(self, arguments: dict, reply: Reply) -> None:
        if arguments.get("list"):
            reply(success(rules=self.traffic.rules()))
            return
        if "clear" in arguments:
            number = arguments["clear"]
            try:
                reply(success(removed=self.traffic.clear_rules(None if number is None else int(number))))
            except KeyError as error:
                raise DriverError(error.args[0]) from None
            return
        method, pattern = _method(arguments["method"]), _path(arguments["path"])
        status, delay, times = arguments.get("status"), float(arguments.get("delay", 0)), int(arguments.get("times", 1))
        if status is not None and not 100 <= int(status) <= 599:
            raise DriverError(f"Status {status} inválido. Use um código HTTP entre 100 e 599.")
        if delay < 0 or times < 0:
            raise DriverError("--delay e --times não podem ser negativos (--times 0 troca sempre).")
        has_body = "body" in arguments
        if status is None and not has_body and not delay:
            raise DriverError("Diga o que fazer: --status, --body, --body-file ou --delay.")
        rule = self.traffic.add_rule(
            method, pattern, None if status is None else int(status), has_body, arguments.get("body"), delay, times,
            no_route=self._route_exists is not None and not self._any_route(method, pattern),
        )
        reply(success(rule=rule))

    def call(self, arguments: dict, reply: Reply) -> None:
        method, path = _method(arguments["method"]), _path(arguments["path"])
        params, body = arguments.get("params") or {}, arguments.get("body")
        threading.Thread(target=self._run_call, args=(method, path, params, body, reply), daemon=True).start()

    def _run_call(self, method: str, path: str, params: dict, body: Any, reply: Reply) -> None:
        try:
            message = success(**self.traffic.direct(method, path, params, body))
        except Exception as error:  # noqa: BLE001 - qualquer falha do backend vira resposta de erro, nunca um traceback.
            message = failure(f"O backend falhou: {type(error).__name__}: {error}")
        self._called.emit(reply, message)

    def _deliver(self, reply: Reply, message: dict[str, Any]) -> None:
        reply(message)

    def _any_route(self, method: str, pattern: str) -> bool:
        return self._route_exists(method, pattern.replace("*", "x"))
