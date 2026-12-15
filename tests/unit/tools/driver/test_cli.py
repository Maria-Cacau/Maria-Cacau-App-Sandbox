"""Linha de comando do driver: argumentos, saída de texto e JSON, e o código de saída.

Cenários:
- `tree` imprime uma linha por elemento e `--json` imprime os dados;
- `click`, `set` e `press` imprimem `ok`, o valor que ficou, o aviso de ainda carregando e o diálogo aberto;
- erro do driver sai com código 1 numa linha `erro: ...` no stderr, sem traceback;
- `shot` manda o caminho absoluto, porque o app roda noutra pasta;
- a sessão do `--session` chega ao cliente; sem ele vale `default`;
- `click --no-wait` manda timeout zero e diz que voltou sem esperar; a ação diz quantas requests causou e quais falharam;
- `requests` imprime uma linha por request com as marcas (trocada, atrasada, driver, em andamento), `--last` e `--clear`;
- `request` imprime pedido e resposta, e `--save` grava só o corpo da resposta em JSON (recusa o que não é JSON);
- `respond` manda o que foi pedido (corpo de `--body` ou `--body-file`), lista e remove regras, e recusa JSON inválido,
  arquivo ausente e comando sem método e caminho;
- `call` manda parâmetros e corpo e imprime a resposta; parâmetro sem `=` é erro;
- `status` de sessão morta é erro com instrução; `open` e `close` descrevem o que fizeram.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from tools.driver import cli, lifecycle, session
from tools.driver.protocol import Command, DriverError


class Calls:
    def __init__(self) -> None:
        self.calls: list[tuple[Path, Command, dict[str, Any]]] = []
        self.answer: dict[str, Any] = {}
        self.error: DriverError | None = None

    def __call__(self, directory: Path, command: Command, patience: float, **arguments: Any) -> dict[str, Any]:
        self.calls.append((directory, command, arguments))
        if self.error:
            raise self.error
        return self.answer


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> Calls:
    calls = Calls()
    monkeypatch.setattr(cli, "call", calls)
    return calls


def entry(number: int = 1, **fields) -> dict:
    return {"number": number, "method": "GET", "path": "/orders?date=x", "status": 200, "duration_ms": 12, "size": 2048,
            "replaced": False, "delay": 0.0, "origin": "app", "in_progress": False, "error": None, **fields}


def detail(**fields) -> dict:
    return {**entry(**fields), "request": {"headers": {}, "params": {}, "body": None},
            "response": {"headers": {"Content-Type": "application/json"}, "body": {"total": 3}, "json": True}}


class TestCli:
    def test_tree_prints_one_line_per_element(self, calls: Calls, capsys):
        # Given
        calls.answer = {"elements": [
            {"depth": 0, "kind": "button", "id": "a.b", "text": "Ok", "value": None, "flags": []},
            {"depth": 1, "kind": "input", "id": None, "text": None, "value": "", "flags": ["sem id"]},
        ]}

        # When
        code = cli.main(["tree"])

        # Then
        assert code == 0
        assert capsys.readouterr().out == 'button a.b "Ok"\n  input - = "" [sem id]\n'
        assert calls.calls[0][1:] == (Command.TREE, {"id": None})

    def test_json_prints_the_data(self, calls: Calls, capsys):
        # Given
        calls.answer = {"id": "a", "value": "x"}

        # When
        cli.main(["read", "a", "--json"])

        # Then
        assert json.loads(capsys.readouterr().out) == {"id": "a", "value": "x"}

    @pytest.mark.parametrize(
        ("answer", "text"),
        [
            ({"settled": True, "pending": 0, "dialog": None}, "ok"),
            ({"settled": True, "pending": 0, "dialog": None, "value": "07/12/2026"}, "ok · valor: 07/12/2026"),
            ({"settled": False, "pending": 2, "dialog": None}, "ok · ainda carregando (2 pedido(s) em andamento); use wait"),
            ({"settled": True, "pending": 0, "dialog": "Limpar"}, "ok · diálogo aberto: 'Limpar'"),
        ],
    )
    def test_action_output(self, calls: Calls, capsys, answer: dict, text: str):
        # Given
        calls.answer = answer

        # When
        code = cli.main(["click", "a.b"])

        # Then
        assert code == 0 and capsys.readouterr().out.strip() == text

    def test_set_and_press_send_their_arguments(self, calls: Calls):
        # Given
        calls.answer = {"settled": True, "pending": 0, "dialog": None}

        # When
        cli.main(["set", "a.b", "Maria", "--timeout", "3"])
        cli.main(["press", "a.b", "Enter"])

        # Then
        assert calls.calls[0][1:] == (Command.SET, {"id": "a.b", "value": "Maria", "timeout": 3.0})
        assert calls.calls[1][1:] == (Command.PRESS, {"id": "a.b", "key": "Enter", "timeout": 10.0})

    def test_error_exits_with_one_line_and_code_one(self, calls: Calls, capsys):
        # Given
        calls.error = DriverError("Não existe o identificador 'x'.")

        # When
        code = cli.main(["click", "x"])

        # Then
        captured = capsys.readouterr()
        assert code == 1 and captured.out == ""
        assert captured.err == "erro: Não existe o identificador 'x'.\n"

    def test_shot_sends_an_absolute_path(self, calls: Calls, capsys):
        # Given
        calls.answer = {"path": "/x/a.png", "size": [10, 20]}

        # When
        cli.main(["shot", "a.png", "--id", "a.b"])

        # Then
        sent = calls.calls[0][2]
        assert Path(sent["path"]).is_absolute() and sent["path"].endswith("a.png") and sent["id"] == "a.b"
        assert "10x20" in capsys.readouterr().out

    def test_session_option_selects_the_directory(self, calls: Calls):
        # Given
        calls.answer = {"settled": True, "pending": 0, "dialog": None}

        # When
        cli.main(["wait"])
        cli.main(["wait", "--session", "outra"])

        # Then
        assert calls.calls[0][0] == session.session_dir("default")
        assert calls.calls[1][0] == session.session_dir("outra")

    def test_status_of_a_dead_session_is_an_error(self, monkeypatch: pytest.MonkeyPatch, capsys):
        # Given
        monkeypatch.setattr(lifecycle, "state", lambda name: lifecycle.State(name, False))

        # When
        code = cli.main(["status"])

        # Then
        assert code == 1 and "tools.driver open" in capsys.readouterr().err

    def test_open_and_close_describe_what_they_did(self, monkeypatch: pytest.MonkeyPatch, capsys):
        # Given
        monkeypatch.setattr(
            lifecycle, "open_session", lambda name, real=False, app=None: lifecycle.State(name, True, 42, {"window": [1240, 800]})
        )
        monkeypatch.setattr(lifecycle, "close_session", lambda name: False)

        # When
        cli.main(["open"])
        cli.main(["close"])

        # Then
        assert capsys.readouterr().out.splitlines() == [
            "sessão default aberta · pid 42 · janela 1240x800", "sessão default não existia",
        ]


class TestCliNetwork:
    def test_no_wait_sends_zero_timeout_and_says_so(self, calls: Calls, capsys):
        # Given
        calls.answer = {"settled": False, "pending": 1, "dialog": None, "requests": {"count": 1, "failed": []}}

        # When
        cli.main(["click", "a.b", "--no-wait"])

        # Then
        assert calls.calls[0][2] == {"id": "a.b", "timeout": 0.0}
        assert "enviado sem esperar" in capsys.readouterr().out

    def test_action_says_how_many_requests_and_which_failed(self, calls: Calls, capsys):
        # Given
        calls.answer = {"settled": True, "pending": 0, "dialog": None,
                        "requests": {"count": 2, "failed": [entry(2, status=500)]}}

        # When
        cli.main(["click", "a.b"])

        # Then
        assert capsys.readouterr().out.strip() == "ok · 2 request(s); falharam: #2 GET /orders?date=x 500"

    def test_requests_prints_one_line_with_marks(self, calls: Calls, capsys):
        # Given
        calls.answer = {"total": 4, "entries": [
            entry(1), entry(2, status=500, replaced=True), entry(3, delay=2.0, origin="driver"),
            entry(4, status=None, duration_ms=None, size=None, in_progress=True), entry(5, error="X: y", status=None)]}

        # When
        cli.main(["requests", "--last", "5"])

        # Then
        assert capsys.readouterr().out.splitlines() == [
            "#1 GET /orders?date=x 200 12ms 2.0KB",
            "#2 GET /orders?date=x 500 12ms 2.0KB [trocada]",
            "#3 GET /orders?date=x 200 12ms 2.0KB [atrasada 2s, driver]",
            "#4 GET /orders?date=x ... [em andamento]",
            "#5 GET /orders?date=x ERRO X: y",
        ]
        assert calls.calls[0][1:] == (Command.REQUESTS, {"last": 5, "clear": False})

    def test_requests_clear_and_empty(self, calls: Calls, capsys):
        # Given
        calls.answer = {"cleared": 3}

        # When
        cli.main(["requests", "--clear"])
        calls.answer = {"entries": [], "total": 0}
        cli.main(["requests"])

        # Then
        assert capsys.readouterr().out.splitlines() == ["histórico limpo (3 request(s))", "nenhuma request ainda"]

    def test_request_prints_both_sides(self, calls: Calls, capsys):
        # Given
        calls.answer = detail()

        # When
        cli.main(["request", "1"])

        # Then
        out = capsys.readouterr().out
        assert out.startswith("#1 GET /orders?date=x 200") and "pedido" in out and "resposta" in out
        assert '"total": 3' in out and "Content-Type: application/json" in out
        assert calls.calls[0][1:] == (Command.REQUEST, {"number": 1})

    def test_request_save_writes_only_the_response_body(self, calls: Calls, tmp_path: Path, capsys):
        # Given
        calls.answer = detail()
        target = tmp_path / "resposta.json"

        # When
        code = cli.main(["request", "1", "--save", str(target)])

        # Then
        assert code == 0 and json.loads(target.read_text()) == {"total": 3}
        assert str(target) in capsys.readouterr().out

    def test_request_save_refuses_a_response_that_is_not_json_or_a_missing_folder(self, calls: Calls, tmp_path: Path, capsys):
        # Given
        calls.answer = {**detail(), "response": {"headers": {}, "body": "texto", "json": False}}

        # When
        not_json = cli.main(["request", "1", "--save", str(tmp_path / "a.json")])
        calls.answer = detail()
        no_folder = cli.main(["request", "1", "--save", str(tmp_path / "nope" / "a.json")])

        # Then
        err = capsys.readouterr().err
        assert (not_json, no_folder) == (1, 1) and "não é JSON" in err and "não existe" in err

    def test_respond_sends_what_was_asked(self, calls: Calls, capsys):
        # Given
        calls.answer = {"rule": {"number": 1, "method": "GET", "path": "/orders/*", "status": 500, "body": {"code": "X"},
                                 "delay": 2.0, "times": 1, "remaining": 1, "hits": 0, "replaces": True, "no_route": True}}

        # When
        cli.main(["respond", "get", "/orders/*", "--status", "500", "--body", '{"code": "X"}', "--delay", "2"])

        # Then
        sent = calls.calls[0][2]
        assert sent == {"method": "get", "path": "/orders/*", "times": 1, "body": {"code": "X"}, "status": 500, "delay": 2.0}
        out = capsys.readouterr().out
        assert out.startswith("regra #1 GET /orders/* · status 500 · corpo") and "atraso 2s" in out and "aviso:" in out

    def test_respond_reads_the_body_from_a_file(self, calls: Calls, tmp_path: Path):
        # Given
        calls.answer = {"rule": {"number": 1, "method": "GET", "path": "/a", "status": 200, "body": [], "delay": 0.0,
                                 "times": 0, "remaining": 0, "hits": 0, "replaces": True, "no_route": False}}
        body = tmp_path / "corpo.json"
        body.write_text('[1, 2]')

        # When
        cli.main(["respond", "GET", "/a", "--body-file", str(body), "--times", "0"])

        # Then
        assert calls.calls[0][2]["body"] == [1, 2] and calls.calls[0][2]["times"] == 0

    def test_respond_list_and_clear(self, calls: Calls, capsys):
        # Given
        calls.answer = {"rules": []}

        # When
        cli.main(["respond", "--list"])
        calls.answer = {"removed": 2}
        cli.main(["respond", "--clear"])
        cli.main(["respond", "--clear", "3"])

        # Then
        assert [c[2] for c in calls.calls] == [{"list": True}, {"clear": None}, {"clear": 3}]
        assert capsys.readouterr().out.splitlines()[:2] == ["nenhuma regra ativa", "2 regra(s) removida(s)"]

    @pytest.mark.parametrize(
        ("argv", "message"),
        [
            (["respond", "GET", "/a", "--body", "{ruim"], "JSON inválido em --body"),
            (["respond", "GET", "/a", "--body-file", "/nao/existe.json"], "Não consegui ler"),
            (["respond", "GET"], "Faltou o método e o caminho"),
            (["call", "GET", "/a", "--body", "{ruim"], "JSON inválido em --body"),
            (["call", "GET", "/a", "--param", "semigual"], "Use --param nome=valor"),
        ],
    )
    def test_invalid_input_is_an_error_before_calling_the_app(self, calls: Calls, capsys, argv: list, message: str):
        # When
        code = cli.main(argv)

        # Then
        assert code == 1 and message in capsys.readouterr().err and calls.calls == []

    def test_call_sends_params_and_body_and_prints_the_response(self, calls: Calls, capsys):
        # Given
        calls.answer = detail(origin="driver")

        # When
        cli.main(["call", "put", "/orders/1/conversion", "--param", "a=1", "--param", "b=x=y", "--body", '{"k": 1}'])

        # Then
        assert calls.calls[0][1:] == (Command.CALL, {
            "method": "put", "path": "/orders/1/conversion", "params": {"a": "1", "b": "x=y"}, "body": {"k": 1}})
        assert "[driver]" in capsys.readouterr().out
