"""Caso de uso: gerencia credenciais da service account."""

from maria_cacau.core import session
from maria_cacau.features.sheets.data import SheetsRepository

from ..data import AuthRepository


class AuthUseCase:
    def __init__(self) -> None:
        self.repository = AuthRepository()
        self._sheets    = SheetsRepository()

    def configure(self, path: str) -> None:
        """Lê o arquivo JSON, salva em storage seguro e autentica o backend com a planilha em uso."""
        sheet_id = self._sheets.active_sheet_id_from_cache()
        self.repository.configure(path, sheet_id)
        session.is_authenticated = True
        session.active_sheet_id = sheet_id
        match = next((s for s in self._sheets.load_all() if s.sheet_id == sheet_id), None)
        session.active_sheet_name = match.name if match else None

    def clear(self) -> bool:
        """Remove credenciais do storage e desautentica o backend."""
        removed = self.repository.clear()
        if removed:
            session.is_authenticated = False
        return removed
