"""Service da Meta — gerencia as credenciais da Conversions API na sessão em memória."""

from ...data_source.errors._errors import CredentialsFormatError
from .session import MetaCredentials, meta_session


class MetaService:
    def connect(self, access_token: object, settings: object) -> None:
        if not isinstance(settings, dict):
            raise CredentialsFormatError()
        dataset_id = settings.get("dataset_id")
        test_event_code = settings.get("test_event_code")
        if not _is_filled(access_token) or not _is_filled(dataset_id):
            raise CredentialsFormatError()
        if test_event_code is not None and not isinstance(test_event_code, str):
            raise CredentialsFormatError()
        meta_session.set(
            MetaCredentials(access_token, dataset_id, test_event_code or None)
        )

    def disconnect(self) -> None:
        meta_session.clear()


def _is_filled(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())
