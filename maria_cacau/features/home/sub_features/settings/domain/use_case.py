"""Caso de uso: montar o que a tela de Configurações exibe a partir das planilhas e do certificado salvos."""

from maria_cacau.assets import strings
from maria_cacau.core import session
from maria_cacau.features.auth.data import AuthRepository
from maria_cacau.features.sheets.data import SheetsRepository

from .models import (
    CertificateModel,
    CertificateRowModel,
    LinkCheck,
    LinkCheckModel,
    SettingsScreenModel,
    SheetRowModel,
)

_ACCOUNT_FIELD = "client_email"


class SettingsUseCase:
    def __init__(self) -> None:
        self.sheets = SheetsRepository()
        self.auth   = AuthRepository()

    def get_screen(self) -> SettingsScreenModel:
        return SettingsScreenModel(
            sheets=self._sheet_rows(),
            certificate=self._certificate(),
        )

    def check_link(self, link: str) -> LinkCheckModel:
        if not self.sheets.is_valid_link(link):
            return LinkCheckModel(LinkCheck.INVALID)
        existing = self.sheets.find_by_link(link)
        if existing:
            return LinkCheckModel(LinkCheck.EXISTING, existing)
        return LinkCheckModel(LinkCheck.NEW)

    def _sheet_rows(self) -> list[SheetRowModel]:
        return [
            SheetRowModel(sheet.sheet_id, sheet.name, sheet.sheet_id == session.active_sheet_id)
            for sheet in self.sheets.load_all()
        ]

    def _certificate(self) -> CertificateModel:
        credentials = self.auth.read_credentials()
        if not credentials:
            return CertificateModel(configured=False, rows=[])

        rows = [
            CertificateRowModel(strings.SETTINGS_CERT_STATUS, strings.SETTINGS_CERT_STATUS_OK),
            CertificateRowModel(
                strings.SETTINGS_CERT_ACCOUNT,
                credentials.get(_ACCOUNT_FIELD) or strings.LBL_NAO_INFORMADO,
                mono=True,
            ),
        ]
        file_name = self.auth.read_credentials_file_name()
        if file_name:
            rows.append(CertificateRowModel(strings.SETTINGS_CERT_FILE, file_name, mono=True))
        return CertificateModel(configured=True, rows=rows)
