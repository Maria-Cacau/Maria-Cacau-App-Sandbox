from maria_cacau.core import session
from maria_cacau.core.error import ErrorModel
from maria_cacau.core.network import HTTPResponseError
from maria_cacau.core.observability import AppEvent, observability
from maria_cacau.features._shared.error_mapper import ErrorMapper
from maria_cacau.features.sheets.data import SheetsRepository

from ..data import AuthRepository


class AppInitUseCase:
    def __init__(self) -> None:
        self._auth   = AuthRepository()
        self._sheets = SheetsRepository()

    def initialize(self) -> None:
        credentials = self._auth.read_credentials()
        session.has_credentials_cached = credentials is not None
        if not credentials:
            return

        sheet_id = self._sheets.active_sheet_id_from_cache()
        session.has_sheet_cached = sheet_id is not None

        try:
            self._auth.pre_login(sheet_id)
            session.is_authenticated = True
        except Exception as error:  # noqa: BLE001 - pré-login é best-effort: qualquer falha deixa o usuário na tela de login.
            observability.log(
                AppEvent.ERROR,
                where='AppInitUseCase.pre_login',
                error=type(error).__name__,
                code=self._code_of(error),
            )
            return

        if not sheet_id:
            return

        session.active_sheet_id = sheet_id
        sheets = self._sheets.load_all()
        match = next((s for s in sheets if s.sheet_id == sheet_id), None)
        session.active_sheet_name = match.name if match else None

    @staticmethod
    def _code_of(error: Exception) -> str | None:
        if isinstance(error, ErrorModel):
            return error.code
        if isinstance(error, HTTPResponseError):
            return ErrorMapper.from_response(error).code
        return None
