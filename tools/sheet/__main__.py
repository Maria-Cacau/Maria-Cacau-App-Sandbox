"""`python -m tools.sheet <comando>`: ver o README desta pasta."""

import argparse
import json
import os
import sys
from pathlib import Path

from . import access, generator, orders


def _write_certificate(target: Path) -> None:
    """Arquivo novo, só do usuário, nunca dentro de um repositório."""
    target = target.expanduser().resolve()
    if any((folder / ".git").exists() for folder in target.parents):
        raise access.SheetAccessError("Não gravo a chave dentro de um repositório git.")
    data = access.credentials()
    try:
        descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except OSError as error:
        raise access.SheetAccessError(
            f"Não consegui criar {target}: {error.strerror}."
        ) from None
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        json.dump(data, file)


def _run(arguments: argparse.Namespace) -> int:
    if arguments.command == "certificate":
        _write_certificate(arguments.file)
        print(f"certificado de teste em {arguments.file}; apague depois de usar")
        return 0
    names = [arguments.sheet] if arguments.sheet else list(access.sheet_ids())
    if arguments.command == "table":
        print("\n\n".join(orders.table(name) for name in names))
        return 0
    client, changed = access.connect(), False
    for name in names:
        sheet, grid = access.open_sheet(client, name), orders.grid(name)
        if arguments.command == "fill":
            print(f"{name}: {generator.fill(sheet, grid)} pedido(s) escrito(s)")
            continue
        problems = generator.differences(sheet, grid)
        changed = changed or bool(problems)
        print(
            f"{name}: "
            + (
                "no estado inicial"
                if not problems
                else "mudou\n  " + "\n  ".join(problems)
            )
        )
    return 1 if changed else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tools.sheet")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in (
        ("fill", "escreve os pedidos, ou devolve ao estado inicial"),
        ("check", "diz se a planilha mudou, célula por célula"),
        ("table", "o que cada pedido testa"),
    ):
        commands.add_parser(name, help=text).add_argument(
            "sheet", nargs="?", choices=list(access.sheet_ids())
        )
    commands.add_parser(
        "certificate", help="grava o certificado de teste para o app selecionar"
    ).add_argument("file", type=Path)
    try:
        return _run(parser.parse_args(argv))
    except access.SheetAccessError as error:
        print(f"erro: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
