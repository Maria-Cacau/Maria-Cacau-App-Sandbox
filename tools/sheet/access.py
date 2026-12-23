"""Acesso às planilhas de teste: a chave da conta de teste e a lista das planilhas que o gerador pode tocar."""

import base64
import json
import os
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

import gspread

KEY = "MC_TEST_SHEET_KEY"
PROJECT = "maria-cacau-teste"
_SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
_SHEETS_FILE = Path(__file__).with_name("sheets.json")


class SheetAccessError(Exception):
    """O gerador não pode seguir; a mensagem diz o que fazer, e nada foi escrito."""


def _from_keychain() -> str:
    if sys.platform != "darwin":
        return ""
    command = ["security", "find-generic-password", "-s", "kings", "-a", KEY, "-w"]
    return subprocess.run(
        command, check=False, capture_output=True, text=True
    ).stdout.strip()


def credentials(environ: Mapping[str, str] = os.environ) -> dict[str, str]:
    """A chave da variável de ambiente ou, no Mac, do chaveiro. Chave de outro projeto é recusada: a da loja nunca
    serve aqui."""
    raw = environ.get(KEY) or _from_keychain()
    if not raw:
        raise SheetAccessError(
            f"Sem a chave da conta de teste: defina {KEY} ou guarde no chaveiro (serviço kings)."
        )
    try:
        data = json.loads(base64.b64decode(raw))
    except ValueError:
        raise SheetAccessError(
            f"O valor de {KEY} não é o JSON da conta em base64."
        ) from None
    if not isinstance(data, dict) or data.get("project_id") != PROJECT:
        raise SheetAccessError(f"A chave não é do projeto {PROJECT}.")
    return data


def sheet_ids() -> dict[str, str]:
    return json.loads(_SHEETS_FILE.read_text(encoding="utf-8"))


def connect() -> gspread.Client:
    return gspread.service_account_from_dict(credentials(), scopes=_SCOPES)


def open_sheet(client: gspread.Client, name: str) -> gspread.Spreadsheet:
    """Abre pelo id e confere o título: um id trocado por engano não é escrito."""
    sheet = client.open_by_key(sheet_ids()[name])
    if sheet.title != name:
        raise SheetAccessError(f"O id de {name!r} abre a planilha {sheet.title!r}.")
    return sheet
