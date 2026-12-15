"""Planilha do modo real: escopo só de leitura no Google e escrita recusada no processo."""

import gspread.http_client
import gspread.worksheet

from maria_cacau.backend.data_source import _google_sheets as google_sheets

from .patching import Patches
from .real_errors import SheetWriteRefusedError

READONLY_SCOPE = "https://www.googleapis.com/auth/spreadsheets.readonly"
_READ_METHODS = frozenset({"get", "head"})


def _refuse_write(*_args, **_kwargs):
    raise SheetWriteRefusedError()


def install(patches: Patches) -> None:
    original = gspread.http_client.HTTPClient.request

    def request(self, method, *args, **kwargs):
        if str(method).lower() not in _READ_METHODS:
            raise SheetWriteRefusedError()
        return original(self, method, *args, **kwargs)

    patches.set(google_sheets, "_SCOPES", [READONLY_SCOPE])
    patches.set(google_sheets.GoogleSheetsDataSource, "update_order", _refuse_write)
    patches.set(gspread.worksheet.Worksheet, "batch_update", _refuse_write)
    patches.set(gspread.http_client.HTTPClient, "request", request)
