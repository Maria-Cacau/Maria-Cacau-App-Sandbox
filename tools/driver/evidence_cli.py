"""Os comandos de evidência do lado do cliente: gravação em GIF, janela de arquivo e comparação de prints."""

import argparse
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import gif
from .client import call
from .protocol import Command, DriverError
from .waiting import DEFAULT_TIMEOUT


def files_note(files: list[dict[str, Any]]) -> str:
    return "; ".join(f"janela de {item['kind']} arquivo respondida: {item['path'] or 'cancelada'}" for item in files)


def _megabytes(size: int) -> str:
    return f"{size / 1024 / 1024:.1f} MB"


def _gif_text(result: dict[str, Any]) -> str:
    width, height = result["size"]
    lines = [f"ok · {result['path']} · {width}x{height} · {result['frames']} quadros · {result['seconds']} s · {_megabytes(result['bytes'])}"]
    return "\n".join([*lines, *(f"aviso: {warning}" for warning in result["warnings"])])


def compare_text(result: dict[str, Any]) -> str:
    if result["same"]:
        return "iguais"
    if "max_diff" not in result:
        first, second = ("x".join(map(str, size)) for size in result["sizes"])
        return f"diferentes: tamanhos {first} e {second}"
    left, top, right, bottom = result["area"]
    return (f"diferentes: diferença máxima {result['max_diff']}/255 · {result['changed_pixels']} pixels · "
            f"área {right - left}x{bottom - top} em ({left}, {top})")


def record(directory: Path, arguments: argparse.Namespace, guard: Callable[[Path], None]) -> tuple[str, Any]:
    if arguments.action == "stop":
        data = call(directory, Command.RECORD, 60, action="stop")
        target = Path(data["path"])
        guard(target)
        result = gif.write(data["frames"], target)
        return _gif_text(result), result
    if not arguments.value:
        raise DriverError("Faltou o arquivo (start) ou o texto (caption). Exemplo: record start /tmp/fluxo.gif --caption Produtos.")
    if arguments.action == "start":
        if Path(arguments.value).suffix.lower() != ".gif":
            raise DriverError("O arquivo da gravação precisa terminar em .gif.")
        guard(Path(arguments.value))
        data = call(directory, Command.RECORD, DEFAULT_TIMEOUT, action="start", path=str(Path(arguments.value).resolve()), caption=arguments.caption)
        return f"gravando em {data['path']}", data
    data = call(directory, Command.RECORD, DEFAULT_TIMEOUT, action="caption", text=arguments.value)
    return "ok", data


def answer_file(directory: Path, arguments: argparse.Namespace) -> tuple[str, Any]:
    if arguments.cancel == bool(arguments.path):
        raise DriverError("Diga o caminho do arquivo ou --cancel. Exemplo: answer-file /tmp/certificado.json")
    path = None if arguments.cancel else str(Path(arguments.path).resolve())
    data = call(directory, Command.ANSWER_FILE, DEFAULT_TIMEOUT, path=path)
    return (f"a próxima janela de arquivo responde: {path}" if path else "a próxima janela de arquivo será cancelada"), data
