import threading
from typing import Final

import gspread
from google.oauth2.service_account import Credentials

from ...core.environment import ENVIRONMENT, AppEnvironment
from . import _utils as utils
from ._normalizer import SheetNormalizer
from ._usage import track_api_usage
from ._viewmodel import _SheetsViewModel
from .errors._handler import _guard

_SCOPES = ["https://www.googleapis.com/auth/spreadsheets"] # Leitura e escrita: a conversão grava Meta Status e Meta Dt Envio.


def _create_client(credentials: dict) -> gspread.Client:
    if ENVIRONMENT is AppEnvironment.TEST:
        from maria_cacau.testing import create_sheets_client
        return create_sheets_client()
    creds  = Credentials.from_service_account_info(credentials, scopes=_SCOPES)
    client = gspread.authorize(creds)
    track_api_usage(client.http_client)
    return client


class GoogleSheetsDataSource:
    """Implementação de DataSourceProtocol para Google Sheets via gspread."""

    def __init__(self) -> None:
        self._client: gspread.Client | None = None
        self._sheet_id: str | None          = None
        self._vm: _SheetsViewModel | None   = None
        self._lock                          = threading.Lock()

    ### Protocol

    def is_ready(self) -> bool:
        return self._vm is not None

    def set_credentials(self, credentials: dict) -> None:
        _guard.validate_credentials(credentials)
        with _guard.authentication():
            self._client = _create_client(credentials)
        if self._sheet_id is not None:
            self._setup_vm()

    def clear_credentials(self) -> None:
        self._client = None
        self._vm     = None

    def clear_sheet(self) -> None:
        self._sheet_id = None
        self._vm       = None

    def set_sheet(self, sheet_id: str) -> None:
        _guard.validate_sheet_id(sheet_id)
        self._sheet_id = sheet_id
        if self._client is not None:
            self._setup_vm()

    def fetch_orders_by_date(self, date: str) -> list[dict]:
        _guard.validate_date(date)
        with self._lock:
            result = self._vm.fetch({date})
            return SheetNormalizer.normalize(result)

    def fetch_orders_by_period(self, start: str, end: str) -> list[dict]:
        _guard.validate_date(start)
        _guard.validate_date(end)
        _guard.validate_date_range(start, end)
        with self._lock:
            result = self._vm.fetch(utils.date_range(start, end))
            return SheetNormalizer.normalize(result)

    def fetch_order_by_number(self, number: str) -> dict | None:
        with self._lock:
            data = self._vm.fetch_by_order_number(number)
            return SheetNormalizer.normalize([data])[0] if data is not None else None

    def update_order(self, number: str, fields: dict[str, str]) -> None:
        _guard.validate_writable_fields(fields)
        with self._lock:
            self._vm.update_order(number, fields)

    ### Interno

    def _setup_vm(self) -> None:
        self._vm = _SheetsViewModel(self._client, self._sheet_id)
        threading.Thread(target=self._vm.prewarm, daemon=True).start()


data_source: Final = GoogleSheetsDataSource()
