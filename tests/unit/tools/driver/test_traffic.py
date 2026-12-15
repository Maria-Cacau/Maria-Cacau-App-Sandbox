"""Tráfego do driver entre o app e o backend.

Cenários:
- `execute` repassa ao client interno, devolve a mesma resposta e grava método, caminho, parâmetros, status, tamanho
  e duração;
- request em andamento aparece marcada, e a que falha no client fica com o erro e a exceção segue;
- o histórico guarda só as últimas N; número que saiu e número que nunca existiu têm mensagens diferentes; o clear
  mantém a numeração;
- regra troca a resposta sem chegar ao backend, por uma vez por padrão, sempre com `times=0`, na ordem de cadastro;
- regra casa por método e por caminho exato ou com `*`, e não casa com outro método ou caminho;
- atraso sozinho dorme e deixa a chamada ir ao backend; atraso com troca dorme e não chega ao backend;
- status sem corpo troca por objeto vazio; corpo sem status vira 200;
- `direct` ignora as regras, marca a origem como driver e devolve o detalhe;
- `caused_since` conta só as do app depois da marca e lista as que falharam;
- segredo no pedido, na resposta e no corpo de `/auth` é gravado já mascarado;
- remover regra por número, todas, e número inexistente.
"""

import json
import threading

import pytest

from maria_cacau.core.network import HTTPMethod, HTTPRequest, HTTPResponse
from tests.mocks.network import (FailingClient, GatedClient, RecordingClient,
                                 json_response)
from tools.driver.masking import MASK
from tools.driver.traffic import Traffic, path_matches


def make(client=None, limit: int = 200, sleeps: list | None = None) -> Traffic:
    sleeps = sleeps if sleeps is not None else []
    return Traffic(client or RecordingClient(json_response(200, {"ok": True})), HTTPRequest, HTTPResponse,
                   limit=limit, sleep=sleeps.append)


def get(path: str = "/orders", **params) -> HTTPRequest:
    return HTTPRequest(path=path, method=HTTPMethod.GET, params=params or None)


def rule(traffic: Traffic, method: str = "GET", pattern: str = "/orders", status=None, body=None, delay=0.0,
         times: int = 1, has_body: bool = False) -> dict:
    return traffic.add_rule(method, pattern, status, has_body, body, delay, times, no_route=False)


class TestTrafficRecording:
    def test_passes_through_and_records(self):
        # Given
        inner = RecordingClient(json_response(200, {"total": 3}))
        traffic = make(inner)

        # When
        response = traffic.execute(get("/orders", date="13/12/2026"))

        # Then
        assert response.status_code == 200 and inner.requests[0].path == "/orders"
        entry = traffic.summaries()["entries"][0]
        assert (entry["number"], entry["method"], entry["path"], entry["status"]) == (
            1, "GET", "/orders?date=13/12/2026", 200)
        assert entry["size"] == len(response.body) and entry["origin"] == "app" and not entry["replaced"]
        assert traffic.detail(1)["response"] == {"headers": {}, "body": {"total": 3}, "json": True}

    def test_marks_a_request_in_progress(self):
        # Given
        gated = GatedClient()
        traffic = make(gated)
        worker = threading.Thread(target=traffic.execute, args=(get(),))

        # When
        worker.start()
        assert gated.entered.wait(timeout=5)
        during = traffic.summaries()["entries"][0]
        gated.release()
        worker.join(timeout=5)

        # Then
        assert during["in_progress"] and during["status"] is None
        assert not traffic.summaries()["entries"][0]["in_progress"]

    def test_records_a_client_failure_and_reraises(self):
        # Given
        traffic = make(FailingClient(RuntimeError("boom")))

        # When / Then
        with pytest.raises(RuntimeError):
            traffic.execute(get())
        entry = traffic.summaries()["entries"][0]
        assert entry["error"] == "RuntimeError: boom" and not entry["in_progress"]

    def test_keeps_only_the_last_entries(self):
        # Given
        traffic = make(limit=3)

        # When
        for _ in range(5):
            traffic.execute(get())

        # Then
        assert [e["number"] for e in traffic.summaries()["entries"]] == [3, 4, 5]
        with pytest.raises(KeyError, match="não está mais no histórico"):
            traffic.detail(1)
        with pytest.raises(KeyError, match="Não existe a request 9"):
            traffic.detail(9)

    def test_clear_keeps_the_numbering(self):
        # Given
        traffic = make()
        traffic.execute(get())

        # When
        cleared = traffic.clear()
        traffic.execute(get())

        # Then
        assert cleared == 1 and [e["number"] for e in traffic.summaries()["entries"]] == [2]

    def test_last_limits_the_listing(self):
        # Given
        traffic = make()
        for _ in range(4):
            traffic.execute(get())

        # When / Then
        assert [e["number"] for e in traffic.summaries(last=2)["entries"]] == [3, 4]
        assert traffic.summaries(last=2)["total"] == 4 and traffic.summaries(last=0)["entries"] == []


class TestTrafficRules:
    def test_replaces_the_response_without_reaching_the_backend_once(self):
        # Given
        inner = RecordingClient()
        traffic = make(inner)
        rule(traffic, status=500, body={"code": "X", "user_message": "falhou"}, has_body=True)

        # When
        first = traffic.execute(get())
        second = traffic.execute(get())

        # Then
        assert first.status_code == 500 and json.loads(first.body) == {"code": "X", "user_message": "falhou"}
        assert len(inner.requests) == 1 and second.status_code == 200
        entries = traffic.summaries()["entries"]
        assert [e["replaced"] for e in entries] == [True, False]
        assert traffic.rules() == []

    def test_times_zero_replaces_always(self):
        # Given
        inner = RecordingClient()
        traffic = make(inner)
        rule(traffic, status=503, times=0)

        # When
        statuses = [traffic.execute(get()).status_code for _ in range(3)]

        # Then
        assert statuses == [503, 503, 503] and inner.requests == [] and traffic.rules()[0]["hits"] == 3

    def test_times_counts_down_then_goes_back_to_the_backend(self):
        # Given
        traffic = make()
        rule(traffic, status=500, times=2)

        # When
        statuses = [traffic.execute(get()).status_code for _ in range(3)]

        # Then
        assert statuses == [500, 500, 200]

    @pytest.mark.parametrize(
        ("pattern", "path", "matches"),
        [("/orders", "/orders", True), ("/orders", "/orders/1", False), ("/orders/*", "/orders/12/conversion", True),
         ("/orders/*/conversion", "/orders/12/conversion", True), ("/o*", "/orders", True), ("/a.b", "/axb", False)],
    )
    def test_path_matching(self, pattern: str, path: str, matches: bool):
        # When / Then
        assert path_matches(pattern, path) is matches

    def test_does_not_match_another_method(self):
        # Given
        traffic = make()
        rule(traffic, method="PUT", status=500)

        # When
        response = traffic.execute(get())

        # Then
        assert response.status_code == 200 and traffic.rules()[0]["hits"] == 0

    def test_status_without_body_is_an_empty_object_and_body_without_status_is_200(self):
        # Given
        traffic = make()
        rule(traffic, "GET", "/a", status=422)
        rule(traffic, "GET", "/b", body={"x": 1}, has_body=True)

        # When
        a, b = traffic.execute(get("/a")), traffic.execute(get("/b"))

        # Then
        assert (a.status_code, json.loads(a.body)) == (422, {})
        assert (b.status_code, json.loads(b.body)) == (200, {"x": 1})

    def test_delay_alone_sleeps_and_still_reaches_the_backend(self):
        # Given
        inner, sleeps = RecordingClient(), []
        traffic = make(inner, sleeps=sleeps)
        rule(traffic, delay=2.5)

        # When
        response = traffic.execute(get())

        # Then
        assert sleeps == [2.5] and len(inner.requests) == 1 and response.status_code == 200
        entry = traffic.summaries()["entries"][0]
        assert entry["delay"] == 2.5 and not entry["replaced"]

    def test_delay_with_replacement_sleeps_and_skips_the_backend(self):
        # Given
        inner, sleeps = RecordingClient(), []
        traffic = make(inner, sleeps=sleeps)
        rule(traffic, status=500, delay=1.0)

        # When
        response = traffic.execute(get())

        # Then
        assert sleeps == [1.0] and inner.requests == [] and response.status_code == 500

    def test_first_registered_rule_wins(self):
        # Given
        traffic = make()
        rule(traffic, status=500)
        rule(traffic, status=404)

        # When
        statuses = [traffic.execute(get()).status_code for _ in range(2)]

        # Then
        assert statuses == [500, 404]

    def test_clear_one_all_and_unknown_rule(self):
        # Given
        traffic = make()
        first, second = rule(traffic, status=500), rule(traffic, status=404)

        # When
        removed_one = traffic.clear_rules(first["number"])
        with pytest.raises(KeyError, match="Não existe a regra 99"):
            traffic.clear_rules(99)
        removed_all = traffic.clear_rules()

        # Then
        assert (removed_one, removed_all) == (1, 1) and second["number"] == 2 and traffic.rules() == []


class TestTrafficDirect:
    def test_direct_ignores_rules_and_marks_the_origin(self):
        # Given
        inner = RecordingClient(json_response(200, {"a": 1}))
        traffic = make(inner)
        rule(traffic, status=500, times=0)

        # When
        detail = traffic.direct("GET", "/orders", {"date": "x"}, None)

        # Then
        assert detail["status"] == 200 and detail["origin"] == "driver" and detail["response"]["body"] == {"a": 1}
        assert inner.requests[0].params == {"date": "x"} and traffic.rules()[0]["hits"] == 0

    def test_caused_since_counts_only_app_requests_after_the_mark(self):
        # Given
        traffic = make()
        traffic.execute(get())
        mark = traffic.mark()
        rule(traffic, "GET", "/bad", status=500)

        # When
        traffic.execute(get("/bad"))
        traffic.execute(get())
        traffic.direct("GET", "/orders", None, None)

        # Then
        caused = traffic.caused_since(mark)
        assert caused["count"] == 2 and [f["number"] for f in caused["failed"]] == [2]


class TestTrafficMasking:
    def test_secrets_are_recorded_masked(self):
        # Given
        inner = RecordingClient(json_response(200, {"access_token": "real-token", "dataset_id": "7"}))
        traffic = make(inner)
        request = HTTPRequest(path="/meta", method=HTTPMethod.PUT, headers={"Authorization": "Bearer real"},
                              params={"token": "p"}, body={"password": "hunter2", "name": "n"})

        # When
        traffic.execute(request)

        # Then
        detail = traffic.detail(1)
        assert detail["request"] == {"headers": {"Authorization": MASK}, "params": {"token": MASK},
                                     "body": {"password": MASK, "name": "n"}}
        assert detail["response"]["body"] == {"access_token": MASK, "dataset_id": "7"}
        assert "real-token" not in json.dumps(detail) and "hunter2" not in json.dumps(detail)
        assert MASK in traffic.summaries()["entries"][0]["path"]

    def test_auth_body_is_hidden_in_request_and_response(self):
        # Given
        traffic = make(RecordingClient(json_response(200, {"private_key": "k", "connected": True})))
        request = HTTPRequest(path="/auth", method=HTTPMethod.POST, body={"client_email": "a@b", "any": "thing"})

        # When
        traffic.execute(request)

        # Then
        detail = traffic.detail(1)
        assert detail["request"]["body"] == MASK and detail["response"]["body"] == MASK
        assert "a@b" not in json.dumps(detail)

    def test_the_rule_body_is_masked_when_listed_but_sent_as_given(self):
        # Given
        traffic = make()
        rule(traffic, status=200, body={"token": "given"}, has_body=True)

        # When
        listed = traffic.rules()[0]["body"]
        sent = json.loads(traffic.execute(get()).body)

        # Then
        assert listed == {"token": MASK} and sent == {"token": "given"}
