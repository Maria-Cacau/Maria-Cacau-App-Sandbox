"""Backend de armazenamento seguro via arquivo protegido no diretório do usuário."""

import base64
from pathlib import Path

from ..environment import DATA_DIR
from ..observability import observability
from ._cipher import FileCipher, PlainCipher, default_cipher
from ._events import StorageEvent
from ._handler import StorageHandler

_BASE_DIR = DATA_DIR
_MAGIC    = b'MC1:'


class FileStorage(StorageHandler[str]):
    """Backend puro: só conhece o arquivo, sem lógica de decisão — quem escolhe usar este backend
    ou o `KeychainStorage` é o `SecurityStorage`."""

    def __init__(self, cipher: FileCipher | None = None) -> None:
        self._cipher = cipher or default_cipher()
        self._warned = False
        self._dir    = _BASE_DIR
        self._dir.mkdir(parents=True, exist_ok=True)

    def save(self, data: str, key: str) -> None:
        path = self._path(key)
        encrypted = self._cipher.encrypt(data.encode('utf-8'))
        path.write_bytes(_MAGIC + base64.b64encode(encrypted))
        try:
            path.chmod(0o600)
        except NotImplementedError:
            pass
        self._log_saved(key)

    def retrieve(self, key: str) -> str | None:
        p = self._path(key)
        if not p.exists():
            return None
        raw = p.read_bytes()

        if not raw.startswith(_MAGIC):
            # Formato anterior (texto puro): regrava já cifrado para o arquivo não ficar legível.
            value = raw.decode('utf-8')
            self.save(value, key)
            observability.log(StorageEvent.LEGACY_MIGRATED, key=key)
            return value

        try:
            decrypted = self._cipher.decrypt(base64.b64decode(raw[len(_MAGIC):]))
            return decrypted.decode('utf-8')
        except (OSError, ValueError):
            observability.log(StorageEvent.DECRYPT_FAILED, key=key)
            return None

    def delete(self, key: str) -> bool:
        p = self._path(key)
        if p.exists():
            p.unlink()
            return True
        return False

    def clean_all(self) -> None:
        for f in self._dir.glob('*.credential'):
            f.unlink()

    def _log_saved(self, key: str) -> None:
        if not isinstance(self._cipher, PlainCipher):
            observability.log(StorageEvent.FILE_ENCRYPTED, key=key)
        elif not self._warned:
            self._warned = True
            observability.log(StorageEvent.ENCRYPTION_UNAVAILABLE, key=key)

    def _path(self, key: str) -> Path:
        safe = key.replace('/', '_').replace('\\', '_')
        return self._dir / f'{safe}.credential'
