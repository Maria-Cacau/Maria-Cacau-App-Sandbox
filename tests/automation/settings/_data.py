"""Dados comuns dos testes de Configurações."""

from maria_cacau_backend.testing.data import SHEET_ID, SHEET_NAME

from tests.support.screens.settings import SheetRow

OTHER_ID = "outra-planilha"
OTHER_NAME = "Outra planilha"
THIRD_NAME = "Terceira planilha"

SEEDED = SheetRow(SHEET_NAME, SHEET_ID, in_use=True)

__all__ = ["OTHER_ID", "OTHER_NAME", "SEEDED", "SHEET_ID", "SHEET_NAME", "THIRD_NAME", "link"]


def link(sheet_id: str) -> str:
    return f"https://example.com/spreadsheets/d/{sheet_id}/edit"
