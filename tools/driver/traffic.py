"""Tráfego entre o app e o backend: grava as requests, troca respostas e atrasa a chamada.

`Traffic` entra no app como o client de rede (`override`), por cima do client que o app já configura:
a request continua passando pela thread de trabalho e pelos signals de sempre, e a resposta trocada
percorre o mesmo caminho de sucesso ou erro. Roda em várias threads, então todo estado fica atrás de
um lock; nada aqui conhece Qt."""

import json
import re
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any
from urllib.parse import urlencode

from . import masking

HISTORY_LIMIT = 200
_JSON_HEADERS = {"Content-Type": "application/json"}


class Origin(StrEnum):
    APP = "app"
    DRIVER = "driver"


@dataclass
class Entry:
    """Uma request já mascarada: o que foi pedido e o que voltou."""

    number: int
    method: str
    path: str
    origin: Origin
    params: dict[str, Any]
    request_headers: dict[str, Any]
    request_body: Any
    started: float
    status: int | None = None
    duration: float | None = None
    size: int | None = None
    response_headers: dict[str, Any] = field(default_factory=dict)
    response_body: Any = None
    response_is_json: bool = False
    replaced: bool = False
    delay: float = 0.0
    error: str | None = None

    @property
    def in_progress(self) -> bool:
        return self.status is None and self.error is None

    @property
    def failed(self) -> bool:
        return self.error is not None or (self.status is not None and self.status >= 400)

    @property
    def target(self) -> str:
        """Caminho com os parâmetros de query, como o usuário o veria numa ferramenta de rede."""
        return f"{self.path}?{urlencode(self.params, safe='/:[]')}" if self.params else self.path

    def summary(self) -> dict[str, Any]:
        return {
            "number": self.number,
            "method": self.method,
            "path": self.target,
            "status": self.status,
            "duration_ms": None if self.duration is None else round(self.duration * 1000),
            "size": self.size,
            "replaced": self.replaced,
            "delay": self.delay,
            "origin": self.origin.value,
            "in_progress": self.in_progress,
            "error": self.error,
        }

    def detail(self) -> dict[str, Any]:
        return {
            **self.summary(),
            "request": {"headers": self.request_headers, "params": self.params, "body": self.request_body},
            "response": {"headers": self.response_headers, "body": self.response_body, "json": self.response_is_json},
        }


@dataclass
class Rule:
    """Troca (e/ou atraso) da próxima resposta que casar com método e caminho."""

    number: int
    method: str
    pattern: str
    status: int | None
    has_body: bool
    body: Any
    delay: float
    times: int
    remaining: int
    hits: int = 0
    no_route: bool = False

    @property
    def replaces(self) -> bool:
        return self.status is not None or self.has_body

    def matches(self, method: str, path: str) -> bool:
        return self.method == method and path_matches(self.pattern, path)

    def as_dict(self) -> dict[str, Any]:
        return {
            "number": self.number,
            "method": self.method,
            "path": self.pattern,
            "status": (200 if self.status is None else self.status) if self.replaces else None,
            "body": masking.mask_value(self.body) if self.has_body else None,
            "delay": self.delay,
            "times": self.times,
            "remaining": self.remaining,
            "hits": self.hits,
            "replaces": self.replaces,
            "no_route": self.no_route,
        }


def path_matches(pattern: str, path: str) -> bool:
    """Caminho exato, ou com `*` valendo qualquer trecho (inclusive barras)."""
    expression = ".*".join(re.escape(part) for part in pattern.split("*"))
    return re.fullmatch(expression, path) is not None


class Traffic:
    """Client de rede que grava as últimas `limit` requests e aplica as regras de troca."""

    def __init__(
        self,
        inner: Any,
        request_type: type,
        response_type: type,
        limit: int = HISTORY_LIMIT,
        clock: Callable[[], float] = time.perf_counter,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._inner = inner
        self._request_type = request_type
        self._response_type = response_type
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        self._entries: deque[Entry] = deque(maxlen=limit)
        self._rules: list[Rule] = []
        self._count = 0
        self._rule_count = 0

    ## Client de rede

    def execute(self, request: Any) -> Any:
        """O contrato de client de rede do app: grava, aplica a regra que casar e devolve a resposta."""
        entry = self._begin(request, Origin.APP)
        rule = self._take_rule(str(request.method), request.path)
        try:
            if rule is not None and rule.delay:
                self._sleep(rule.delay)
            if rule is not None and rule.replaces:
                response = self._replacement(rule)
            else:
                response = self._inner.execute(request)
        except Exception as error:
            self._fail(entry, error)
            raise
        self._finish(entry, response, replaced=rule is not None and rule.replaces, delay=rule.delay if rule else 0.0)
        return response

    def direct(self, method: str, path: str, params: dict[str, str] | None, body: Any) -> dict[str, Any]:
        """Chama o backend sem regras, como o driver e não como a tela; devolve o detalhe da request."""
        request = self._request_type(path=path, method=method, params=params or None, body=body)
        entry = self._begin(request, Origin.DRIVER)
        try:
            response = self._inner.execute(request)
        except Exception as error:
            self._fail(entry, error)
            raise
        self._finish(entry, response, replaced=False, delay=0.0)
        return self.detail(entry.number)

    def _replacement(self, rule: Rule) -> Any:
        body = rule.body if rule.has_body else {}
        return self._response_type(
            status_code=200 if rule.status is None else rule.status,
            headers=dict(_JSON_HEADERS),
            body=json.dumps(body, ensure_ascii=False).encode(),
        )

    ## Histórico

    def mark(self) -> int:
        """Posição atual do histórico, para depois perguntar o que as requests do app causaram desde então."""
        with self._lock:
            return self._count

    def caused_since(self, mark: int) -> dict[str, Any]:
        """Quantas requests do app começaram depois da marca e quais falharam."""
        with self._lock:
            caused = [e for e in self._entries if e.number > mark and e.origin is Origin.APP]
            return {"count": len(caused), "failed": [e.summary() for e in caused if e.failed]}

    def summaries(self, last: int | None = None) -> dict[str, Any]:
        with self._lock:
            entries = list(self._entries)
            if last is not None:
                entries = entries[-last:] if last > 0 else []
            return {"entries": [e.summary() for e in entries], "total": len(self._entries)}

    def detail(self, number: int) -> dict[str, Any]:
        """O detalhe da request; `KeyError` com a explicação quando ela não existe mais ou nunca existiu."""
        with self._lock:
            for entry in self._entries:
                if entry.number == number:
                    return entry.detail()
            if 0 < number <= self._count:
                raise KeyError(f"A request {number} não está mais no histórico (guardo as últimas {self._entries.maxlen}; requests --clear também apaga).")
            raise KeyError(f"Não existe a request {number}. Veja os números com: requests.")

    def clear(self) -> int:
        """Esvazia o histórico; a numeração continua, então um número antigo nunca vira outra request."""
        with self._lock:
            cleared = len(self._entries)
            self._entries.clear()
            return cleared

    ## Regras

    def add_rule(
        self, method: str, pattern: str, status: int | None, has_body: bool, body: Any, delay: float, times: int,
        no_route: bool,
    ) -> dict[str, Any]:
        with self._lock:
            self._rule_count += 1
            rule = Rule(self._rule_count, method, pattern, status, has_body, body, delay, times, times, no_route=no_route)
            self._rules.append(rule)
            return rule.as_dict()

    def rules(self) -> list[dict[str, Any]]:
        with self._lock:
            return [rule.as_dict() for rule in self._rules]

    def clear_rules(self, number: int | None = None) -> int:
        """Remove a regra `number`, ou todas; `KeyError` quando o número não existe."""
        with self._lock:
            if number is None:
                removed, self._rules = len(self._rules), []
                return removed
            remaining = [rule for rule in self._rules if rule.number != number]
            if len(remaining) == len(self._rules):
                raise KeyError(f"Não existe a regra {number}. Veja os números com: respond --list.")
            self._rules = remaining
            return 1

    def _take_rule(self, method: str, path: str) -> Rule | None:
        """A primeira regra que casa; consome uma das vezes e sai da lista quando acabam."""
        with self._lock:
            for rule in self._rules:
                if rule.matches(method, path):
                    rule.hits += 1
                    if rule.times:
                        rule.remaining -= 1
                        if rule.remaining == 0:
                            self._rules.remove(rule)
                    return rule
        return None

    ## Gravação

    def _begin(self, request: Any, origin: Origin) -> Entry:
        with self._lock:
            self._count += 1
            entry = Entry(
                number=self._count,
                method=str(request.method),
                path=request.path,
                origin=origin,
                params=masking.mask_mapping(request.params),
                request_headers=masking.mask_mapping(request.headers),
                request_body=masking.mask_body(request.path, request.body),
                started=self._clock(),
            )
            self._entries.append(entry)
            return entry

    def _finish(self, entry: Entry, response: Any, replaced: bool, delay: float) -> None:
        body, is_json = masking.mask_raw(entry.path, response.body)
        with self._lock:
            entry.status = response.status_code
            entry.duration = self._clock() - entry.started
            entry.size = len(response.body)
            entry.response_headers = masking.mask_mapping(response.headers)
            entry.response_body = body
            entry.response_is_json = is_json
            entry.replaced = replaced
            entry.delay = delay

    def _fail(self, entry: Entry, error: Exception) -> None:
        with self._lock:
            entry.duration = self._clock() - entry.started
            entry.error = f"{type(error).__name__}: {error}"
