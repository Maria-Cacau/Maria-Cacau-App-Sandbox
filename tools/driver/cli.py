"""Linha de comando do driver: `python -m tools.driver <comando>`."""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from . import (compare, data_mode, evidence_cli, lifecycle, output_guard,
               session)
from .client import call
from .element import Element
from .protocol import Command, DriverError
from .waiting import DEFAULT_TIMEOUT


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m tools.driver", description="Manuseia o app Maria Cacau em dev, como um usuário.")
    commands = parser.add_subparsers(dest="command", required=True)

    def add(name: str, help_text: str, *arguments: tuple[str, dict], timeout: bool = False, as_json: bool = True):
        sub = commands.add_parser(name, help=help_text)
        sub.add_argument("--session", default=session.DEFAULT_NAME, help="nome da sessão (padrão: default)")
        for flag, options in arguments:
            sub.add_argument(flag, **options)
        if timeout:
            sub.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="segundos de espera pelo app assentar")
        if as_json:
            sub.add_argument("--json", action="store_true", help="saída em JSON")
        return sub

    add(
        "open", "sobe o app isolado e volta quando ele iniciou; sem --real, com dados fictícios",
        ("--real", {"action": "store_true", "help": "usa os dados reais da máquina, só para leitura (vale pela sessão toda)"}),
        ("--source", {"metavar": "PASTA", "help": "roda o app de outro worktree do repositório, com o driver deste (só dados fictícios)"}),
    )
    add("tree", "o que está visível agora", ("id", {"nargs": "?", "help": "só este elemento e o que está dentro dele"}))
    no_wait = ("--no-wait", {"action": "store_true", "help": "volta sem esperar o app assentar (para ver o carregamento)"})
    add("click", "clica num elemento", ("id", {}), no_wait, timeout=True)
    add("set", "digita um valor (texto, ou data dd/mm/aaaa)", ("id", {}), ("value", {}), no_wait, timeout=True)
    add("press", "aperta uma tecla (Enter, Escape, Tab, Ctrl+A...)", ("id", {}), ("key", {}), no_wait, timeout=True)
    add("read", "lê o valor completo (tabela, texto, data)", ("id", {}))
    add("shot", "salva um print da janela, ou de um elemento", ("file", {}), ("--id", {"help": "só este elemento"}), as_json=True)
    add("wait", "espera o app assentar", timeout=True)
    add(
        "requests", "as requests do app desde a abertura",
        ("--last", {"type": int, "help": "só as N últimas"}),
        ("--clear", {"action": "store_true", "help": "esquece as requests até agora"}),
    )
    add(
        "request", "pedido e resposta completos de uma request", ("number", {"type": int}),
        ("--save", {"metavar": "ARQUIVO", "help": "grava o corpo da resposta em JSON, para editar e devolver com respond"}),
    )
    respond = add(
        "respond", "troca a próxima resposta que casar, sem chegar ao backend",
        ("method", {"nargs": "?", "help": "GET, POST, PUT ou DELETE"}),
        ("path", {"nargs": "?", "help": "caminho exato ou com *"}),
        ("--status", {"type": int, "help": "código HTTP da resposta trocada"}),
        ("--delay", {"type": float, "help": "segundos de atraso; sozinho, atrasa a resposta de verdade"}),
        ("--times", {"type": int, "default": 1, "help": "quantas respostas trocar (padrão 1; 0 = sempre)"}),
        ("--list", {"action": "store_true", "help": "mostra as regras ativas"}),
        ("--clear", {"nargs": "?", "type": int, "const": 0, "help": "remove a regra N, ou todas"}),
    )
    body = respond.add_mutually_exclusive_group()
    body.add_argument("--body", help="corpo da resposta, em JSON")
    body.add_argument("--body-file", metavar="ARQUIVO", help="corpo da resposta, de um arquivo JSON")
    add(
        "call", "chama o backend direto, sem passar pela tela",
        ("method", {}), ("path", {}),
        ("--param", {"action": "append", "default": [], "metavar": "k=v", "help": "parâmetro de query (repetível)"}),
        ("--body", {"help": "corpo do pedido, em JSON"}),
        timeout=True,
    )
    add(
        "record", "grava a janela em GIF: start, stop e caption",
        ("action", {"choices": ["start", "stop", "caption"]}),
        ("value", {"nargs": "?", "help": "start: o arquivo .gif; caption: o texto"}),
        ("--caption", {"help": "legenda fixa embaixo do GIF (start)"}),
    )
    add("answer-file", "responde a próxima janela de abrir ou salvar arquivo",
        ("path", {"nargs": "?", "help": "caminho completo do arquivo"}),
        ("--cancel", {"action": "store_true", "help": "cancela a próxima janela"}))
    add("clipboard", "o texto que o app copiou")
    compare_parser = commands.add_parser("compare", help="compara dois prints: iguais, ou a diferença máxima e a área")
    compare_parser.add_argument("first")
    compare_parser.add_argument("second")
    compare_parser.add_argument("--json", action="store_true", help="saída em JSON")
    add("status", "estado da sessão")
    add("close", "encerra o app e limpa a sessão", as_json=False)
    return parser


def _directory(name: str) -> Path:
    return session.session_dir(name)


def _tree_lines(data: dict[str, Any]) -> list[str]:
    return [Element(**element).line() for element in data["elements"]]


def _size(size: int | None) -> str:
    if size is None:
        return "-"
    return f"{size}B" if size < 1024 else f"{size / 1024:.1f}KB"


def _marks(entry: dict[str, Any]) -> str:
    marks = ["trocada"] if entry["replaced"] else []
    if entry["delay"]:
        marks.append(f"atrasada {entry['delay']:g}s")
    if entry["origin"] == "driver":
        marks.append("driver")
    if entry["in_progress"]:
        marks.append("em andamento")
    return f" [{', '.join(marks)}]" if marks else ""


def _request_line(entry: dict[str, Any]) -> str:
    head = f"#{entry['number']} {entry['method']} {entry['path']}"
    if entry["error"]:
        return f"{head} ERRO {entry['error']}{_marks(entry)}"
    if entry["in_progress"]:
        return f"{head} ...{_marks(entry)}"
    return f"{head} {entry['status']} {entry['duration_ms']}ms {_size(entry['size'])}{_marks(entry)}"


def _body_text(body: Any) -> str:
    if body is None:
        return "(vazio)"
    return body if isinstance(body, str) else json.dumps(body, indent=2, ensure_ascii=False)


def _indent(text: str) -> str:
    return "\n".join(f"  {line}" for line in text.splitlines())


def _headers_text(headers: dict[str, Any]) -> str:
    return "\n".join(f"{name}: {value}" for name, value in headers.items()) or "(nenhum)"


def _section(title: str, headers: dict[str, Any], body: Any) -> list[str]:
    return [title, "  cabeçalhos", _indent(_indent(_headers_text(headers))), "  corpo", _indent(_indent(_body_text(body)))]


def _detail_text(data: dict[str, Any]) -> str:
    request, response = data["request"], data["response"]
    lines = [_request_line(data), *_section("pedido", request["headers"], request["body"]),
             *_section("resposta", response["headers"], response["body"])]
    return "\n".join(lines)


def _short(text: str, limit: int = 60) -> str:
    return text if len(text) <= limit else f"{text[:limit]}… ({len(text)} caracteres)"


def _rule_text(rule: dict[str, Any]) -> str:
    effects = []
    if rule["replaces"]:
        effects.append(f"status {rule['status']}")
        if rule["body"] is not None:
            effects.append(f"corpo {_short(json.dumps(rule['body'], ensure_ascii=False))}")
    if rule["delay"]:
        effects.append(f"atraso {rule['delay']:g}s")
    uses = "sempre" if not rule["times"] else f"restam {rule['remaining']} de {rule['times']}"
    text = f"#{rule['number']} {rule['method']} {rule['path']} · {' · '.join(effects)} · {uses} · casou {rule['hits']}x"
    if rule["no_route"]:
        text += "\naviso: nenhuma rota do backend casa com esse método e caminho; confira com requests"
    return text


def _requests_text(data: dict[str, Any]) -> str:
    if "cleared" in data:
        return f"histórico limpo ({data['cleared']} request(s))"
    return "\n".join(_request_line(entry) for entry in data["entries"]) or "nenhuma request ainda"


def _respond_text(data: dict[str, Any]) -> str:
    if "rules" in data:
        return "\n".join(_rule_text(rule) for rule in data["rules"]) or "nenhuma regra ativa"
    if "removed" in data:
        return f"{data['removed']} regra(s) removida(s)"
    return f"regra {_rule_text(data['rule'])}"


def _requests_note(caused: dict[str, Any]) -> str:
    count, failed = caused["count"], caused["failed"]
    note = f"{count} request(s)"
    if failed:
        note += "; falharam: " + ", ".join(f"#{e['number']} {e['method']} {e['path']} {e['error'] or e['status']}" for e in failed)
    return note


def _json_argument(text: str, flag: str) -> Any:
    try:
        return json.loads(text)
    except ValueError as error:
        raise DriverError(f"JSON inválido em {flag}: {error}. Confira aspas e vírgulas.") from None


def _body_argument(arguments: argparse.Namespace) -> dict[str, Any]:
    """O corpo dado em `--body` ou `--body-file`, já decodificado; sem nenhum dos dois, nada."""
    if arguments.body is not None:
        return {"body": _json_argument(arguments.body, "--body")}
    if getattr(arguments, "body_file", None):
        try:
            text = Path(arguments.body_file).read_text(encoding="utf-8")
        except OSError:
            raise DriverError(f"Não consegui ler {arguments.body_file}. Confira o caminho do arquivo.") from None
        return {"body": _json_argument(text, "--body-file")}
    return {}


def _params(pairs: list[str]) -> dict[str, str]:
    params = {}
    for pair in pairs:
        name, separator, value = pair.partition("=")
        if not separator or not name:
            raise DriverError(f"Parâmetro {pair!r} inválido. Use --param nome=valor.")
        params[name] = value
    return params


def _save(path: str, data: dict[str, Any]) -> str:
    if not data["response"]["json"]:
        raise DriverError(f"A resposta da request {data['number']} não é JSON, então não dá para salvar. Veja com: request {data['number']}.")
    target = Path(path)
    if not target.parent.is_dir():
        raise DriverError(f"A pasta {target.parent} não existe. Crie-a antes de salvar.")
    target.write_text(json.dumps(data["response"]["body"], indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return f"{_request_line(data)}\nresposta salva em {target}"


def _action_text(data: dict[str, Any], no_wait: bool = False) -> str:
    parts = ["ok"]
    if data.get("value"):
        parts.append(f"valor: {data['value']}")
    if no_wait:
        parts.append("enviado sem esperar; use tree, shot, requests ou wait")
    elif "requests" in data:
        parts.append(_requests_note(data["requests"]))
    if not no_wait and not data.get("settled", True):
        parts.append(f"ainda carregando ({data['pending']} pedido(s) em andamento); use wait")
    if data.get("files"):
        parts.append(evidence_cli.files_note(data["files"]))
    if data.get("dialog"):
        parts.append(f"diálogo aberto: {data['dialog']!r}")
    return " · ".join(parts)


def _status_text(name: str, state: lifecycle.State) -> str:
    data = state.data or {}
    window = "x".join(map(str, data.get("window", [])))
    return (
        f"sessão {name}: aberta · pid {state.pid} · janela {window} · "
        f"pedidos {data.get('pending', '?')} · diálogo {data.get('dialog') or '-'} · {data.get('uptime', '?')}s"
    )


def _respond_arguments(arguments: argparse.Namespace) -> dict[str, Any]:
    if arguments.list:
        return {"list": True}
    if arguments.clear is not None:
        return {"clear": arguments.clear or None}
    if not arguments.method or not arguments.path:
        raise DriverError("Faltou o método e o caminho. Exemplo: respond GET /orders/day --status 500. Para ver as regras: respond --list.")
    sent: dict[str, Any] = {
        "method": arguments.method, "path": arguments.path, "times": arguments.times, **_body_argument(arguments),
    }
    for name in ("status", "delay"):
        if getattr(arguments, name) is not None:
            sent[name] = getattr(arguments, name)
    return sent


def _guard_path(name: str, path: Path) -> None:
    """Com dados reais, nada é gravado dentro de um repositório git nem da pasta de dados reais."""
    if lifecycle.is_real(name):
        output_guard.refuse_output(path, data_mode.real_data_dir())


def _marked(text: str, data: Any, real: bool) -> tuple[str, Any]:
    """No modo real, o texto abre com o aviso e os dados dizem o modo."""
    if not real:
        return text, data
    return f"{data_mode.REAL_BANNER}\n{text}", {**(data or {}), "data_mode": "real"}


def run(arguments: argparse.Namespace) -> tuple[str, Any]:
    """Executa o comando e devolve o texto para o terminal e os dados para `--json`."""
    command = arguments.command
    if command == "compare":
        result = compare.compare(arguments.first, arguments.second)
        return evidence_cli.compare_text(result), result
    name = arguments.session
    if command == "open":
        state = lifecycle.open_session(name, real=arguments.real, app=arguments.source)
        origin = f" · app de {arguments.source}" if arguments.source else ""
        return _marked(f"sessão {name} aberta · pid {state.pid} · janela {'x'.join(map(str, state.data['window']))}{origin}", state.data, arguments.real)
    if command == "close":
        closed = lifecycle.close_session(name)
        return (f"sessão {name} fechada" if closed else f"sessão {name} não existia"), {"closed": closed}
    if command == "status":
        state = lifecycle.state(name)
        if not state.alive:
            raise DriverError(f"A sessão {name!r} não está aberta (app encerrado ou nunca aberto). Abra com: python -m tools.driver open --session {name}")
        return _marked(_status_text(name, state), state.data, lifecycle.is_real(name))

    directory = _directory(name)
    timeout = getattr(arguments, "timeout", DEFAULT_TIMEOUT)
    match command:
        case "tree":
            data = call(directory, Command.TREE, timeout, id=arguments.id)
            return _marked("\n".join(_tree_lines(data)), data, lifecycle.is_real(name))
        case "read":
            data = call(directory, Command.READ, timeout, id=arguments.id)
            return data["value"], data
        case "shot":
            _guard_path(name, Path(arguments.file))
            data = call(directory, Command.SHOT, timeout, path=str(Path(arguments.file).resolve()), id=arguments.id)
            return f"ok · {data['path']} · {data['size'][0]}x{data['size'][1]}", data
        case "record":
            return evidence_cli.record(directory, arguments, lambda path: _guard_path(name, path))
        case "answer-file":
            return evidence_cli.answer_file(directory, arguments)
        case "clipboard":
            data = call(directory, Command.CLIPBOARD, timeout)
            return data["text"] or "(vazia)", data
        case "requests":
            data = call(directory, Command.REQUESTS, timeout, last=arguments.last, clear=arguments.clear)
            return _requests_text(data), data
        case "request":
            if arguments.save:
                _guard_path(name, Path(arguments.save))
            data = call(directory, Command.REQUEST, timeout, number=arguments.number)
            return (_save(arguments.save, data) if arguments.save else _detail_text(data)), data
        case "respond":
            data = call(directory, Command.RESPOND, timeout, **_respond_arguments(arguments))
            return _respond_text(data), data
        case "call":
            data = call(
                directory, Command.CALL, timeout + 5, method=arguments.method, path=arguments.path,
                params=_params(arguments.param), **_body_argument(arguments),
            )
            return _detail_text(data), data
    no_wait = getattr(arguments, "no_wait", False)
    timeout = 0.0 if no_wait else timeout
    match command:
        case "click":
            data = call(directory, Command.CLICK, timeout + 5, id=arguments.id, timeout=timeout)
        case "set":
            data = call(directory, Command.SET, timeout + 5, id=arguments.id, value=arguments.value, timeout=timeout)
        case "press":
            data = call(directory, Command.PRESS, timeout + 5, id=arguments.id, key=arguments.key, timeout=timeout)
        case _:
            data = call(directory, Command.WAIT, timeout + 5, timeout=timeout)
    return _action_text(data, no_wait), data


def main(argv: Sequence[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    try:
        text, data = run(arguments)
    except DriverError as error:
        print(f"erro: {error}", file=sys.stderr)
        return 1
    print(json.dumps(data, ensure_ascii=False) if getattr(arguments, "json", False) else text)
    return 0
