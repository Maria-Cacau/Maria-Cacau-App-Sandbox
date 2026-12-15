import functools
import json
from contextlib import contextmanager

import google.auth.exceptions
import gspread
import requests

from .._utils import normalize_date, to_datetime
from ..sheet_mapper import WRITABLE_COLS
from ._errors import (ApiQuotaExceededError, ApiUnexpectedResponseError,
                      CredentialsFileCorruptedError,
                      CredentialsFileNotFoundError, CredentialsFormatError,
                      CredentialsSaveError, InvalidCredentialsError,
                      InvalidDateFormatError, InvalidDateRangeError,
                      NetworkTimeoutError, NetworkUnavailableError,
                      SheetAccessDeniedError, SheetFieldNotWritableError,
                      SheetIdInvalidError, SheetNotFoundError,
                      TokenExpiredError)


def _is_valid_date(value: str) -> bool:
    return normalize_date(value) is not None


class _SheetsGuard:

    # ── Context managers ──────────────────────────────────────────────────

    @contextmanager
    def credentials_file(self, path: str):
        try:
            yield
        except FileNotFoundError as err:
            raise CredentialsFileNotFoundError(path=path) from err

    @contextmanager
    def local_storage(self):
        try:
            yield
        except OSError as err:
            raise CredentialsSaveError() from err

    @contextmanager
    def authentication(self):
        try:
            yield
        except json.JSONDecodeError as err:
            raise CredentialsFileCorruptedError() from err
        except KeyError as err:
            raise CredentialsFormatError() from err
        except google.auth.exceptions.TransportError as err:
            raise NetworkUnavailableError() from err
        except Exception as err:
            raise InvalidCredentialsError() from err

    # ── Validações ────────────────────────────────────────────────────────

    def validate_credentials(self, credentials: dict) -> None:
        if not credentials:
            raise CredentialsFormatError()

    def validate_sheet_id(self, sheet_id: str) -> None:
        if not sheet_id or not sheet_id.strip():
            raise SheetIdInvalidError(sheet_id=sheet_id)

    def validate_date(self, value: str) -> None:
        if not _is_valid_date(value):
            raise InvalidDateFormatError(value=value)

    def validate_date_range(self, start: str, end: str) -> None:
        if to_datetime(normalize_date(end)) < to_datetime(normalize_date(start)):
            raise InvalidDateRangeError(start=start, end=end)

    def validate_writable_fields(self, fields: dict[str, str]) -> None:
        invalid = set(fields) - WRITABLE_COLS
        if invalid:
            raise SheetFieldNotWritableError(fields=invalid)


_guard = _SheetsGuard()


# ── Decorators ────────────────────────────────────────────────────────────

def handle_api(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except gspread.exceptions.APIError as e:
            if e.response.status_code == 429:
                raise ApiQuotaExceededError() from e
            # Estado reaproveitado entre chamadas (aba aberta, linhas conhecidas) pode ter ficado
            # inválido — ex.: aba renomeada. Descarta para a próxima chamada começar do zero.
            if args and hasattr(args[0], "on_api_error"):
                args[0].on_api_error()
            raise ApiUnexpectedResponseError(cause=e) from e
        except gspread.exceptions.SpreadsheetNotFound as err:
            raise SheetNotFoundError() from err
        except PermissionError as err:
            raise SheetAccessDeniedError() from err
        except google.auth.exceptions.RefreshError as err:
            raise TokenExpiredError() from err
        # Timeout before ConnectionError: ConnectTimeout is both, and must stay a timeout.
        except requests.exceptions.Timeout as err:
            raise NetworkTimeoutError() from err
        except (google.auth.exceptions.TransportError, requests.exceptions.ConnectionError) as err:
            raise NetworkUnavailableError() from err
    return wrapper
