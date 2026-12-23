"""Repository da feature Auth: gerencia storage seguro e chamadas ao backend."""

import json
from pathlib import Path

from maria_cacau.core.environment import DATA_DIR
from maria_cacau.core.network import HTTPResponseError
from maria_cacau.core.storage import CacheStorage, SecurityStorage, StorageKey
from maria_cacau.features._shared import ErrorMapper

from ..domain.errors import (
    InvalidCertificateFileError,
    InvalidMetaCredentialsError,
    NoCachedCredentialsError,
)
from .apis import ConnectAuthAPI, ConnectMetaAPI, DisconnectAuthAPI, DisconnectMetaAPI

# Bloco próprio do app dentro do JSON da service account — sai antes de salvar, para a credencial
# do Google guardada continuar idêntica ao arquivo original.
_APP_BLOCK = "maria_cacau"

_REJECTED_CREDENTIALS_CODES = {"DS04", "DS05"}

_security = SecurityStorage()
_cache    = CacheStorage(DATA_DIR)


class AuthRepository:
    def configure(self, path: str, sheet_id: str | None = None) -> None:
        """Lê o JSON do caminho, envia ao backend e persiste apenas se der sucesso."""
        try:
            with open(path, encoding="utf-8") as f:
                credentials = json.load(f)
        except ValueError as err:
            raise InvalidCertificateFileError("O arquivo não é um JSON válido.") from err
        if not isinstance(credentials, dict):
            raise InvalidCertificateFileError("O JSON do arquivo não é um objeto.")

        meta = self._parse_meta(credentials.pop(_APP_BLOCK, None))

        try:
            ConnectAuthAPI().with_credentials(credentials, sheet_id=sheet_id).call()
        except HTTPResponseError as e:
            error = ErrorMapper.from_response(e)
            if error.code in _REJECTED_CREDENTIALS_CODES:
                raise InvalidCertificateFileError(error.dev_message) from e
            raise error from e
        _security.save(json.dumps(credentials), StorageKey.GOOGLE_CREDENTIALS)
        _cache.save(Path(path).name, StorageKey.GOOGLE_CREDENTIALS_FILE)

        if meta:
            _security.save(meta["access_token"], StorageKey.META_ACCESS_TOKEN)
            _cache.save(
                {"dataset_id": meta["dataset_id"], "test_event_code": meta.get("test_event_code") or None},
                StorageKey.META_SETTINGS,
            )
        else:
            self._clear_meta()

    def pre_login(self, sheet_id: str | None) -> None:
        """Reenvia credenciais ao backend com o sheet_id atual."""
        credentials = self.read_credentials()
        if not credentials:
            raise NoCachedCredentialsError()
        ConnectAuthAPI().with_credentials(credentials, sheet_id=sheet_id).call()

    def read_credentials(self) -> dict | None:
        """Lê credenciais do storage sem fazer chamada HTTP."""
        raw = _security.retrieve(StorageKey.GOOGLE_CREDENTIALS)
        return json.loads(raw) if raw else None

    def read_credentials_file_name(self) -> str | None:
        """Nome do arquivo (sem a pasta) escolhido na última configuração do certificado."""
        return _cache.retrieve(StorageKey.GOOGLE_CREDENTIALS_FILE)

    def clear(self) -> bool:
        """Remove credenciais do storage e desautentica o backend."""
        removed = _security.delete(StorageKey.GOOGLE_CREDENTIALS)
        _cache.delete(StorageKey.GOOGLE_CREDENTIALS_FILE)
        self._clear_meta()
        if removed:
            DisconnectAuthAPI().call()
        return removed

    def connect_meta(self) -> bool:
        """Envia ao backend a credencial da Meta guardada. Devolve `False`, sem chamada, se não houver."""
        access_token = _security.retrieve(StorageKey.META_ACCESS_TOKEN)
        settings = _cache.retrieve(StorageKey.META_SETTINGS) or {}
        if not access_token or not settings.get("dataset_id"):
            return False
        # O arquivo do certificado aceita dataset numérico; o backend só aceita texto.
        body = {"dataset_id": str(settings["dataset_id"]), "test_event_code": settings.get("test_event_code")}
        try:
            ConnectMetaAPI(access_token, body).call()
        except HTTPResponseError as e:
            raise ErrorMapper.from_response(e) from e
        return True

    def disconnect_meta(self) -> None:
        """Tira a credencial da Meta do backend; a guardada no app não muda."""
        DisconnectMetaAPI().call()

    @staticmethod
    def _clear_meta() -> None:
        _security.delete(StorageKey.META_ACCESS_TOKEN)
        _cache.delete(StorageKey.META_SETTINGS)

    @staticmethod
    def _parse_meta(block: object) -> dict | None:
        """Valida antes de qualquer gravação — bloco inválido não salva nada, nem pela metade."""
        if block is None:
            return None
        if not isinstance(block, dict):
            raise InvalidMetaCredentialsError()
        if "meta" not in block:
            return None
        meta = block["meta"]
        if not isinstance(meta, dict) or not isinstance(meta.get("access_token"), str) or not meta["access_token"].strip() or not str(meta.get("dataset_id") or "").strip():
            raise InvalidMetaCredentialsError()
        return meta
