"""Estado inicial do ambiente de teste: app já autenticado e com uma planilha conectada."""

import json

from maria_cacau_backend.testing.data import SHEET_ID, SHEET_NAME

from maria_cacau.core.environment import DATA_DIR
from maria_cacau.core.storage import CacheStorage, SecurityStorage, StorageKey

_FAKE_SERVICE_ACCOUNT = {
    "type":         "service_account",
    "project_id":   "mc-test-mode",
    "client_email": "test-mode@mc-test-mode.example.com",
    "private_key":  "fake-test-mode-no-key-material",
}

_FAKE_META_TOKEN = "fake-meta-token-for-tests"
_FAKE_DATASET_ID = "000000000000000"


def seed_storage() -> None:
    SecurityStorage().save(json.dumps(_FAKE_SERVICE_ACCOUNT), StorageKey.GOOGLE_CREDENTIALS)
    CacheStorage(DATA_DIR).save([{"nome": SHEET_NAME, "sheet_id": SHEET_ID}], StorageKey.SHEETS)
    CacheStorage(DATA_DIR).save(SHEET_ID, StorageKey.ACTIVE_SHEET)


def seed_meta_credentials() -> None:
    SecurityStorage().save(_FAKE_META_TOKEN, StorageKey.META_ACCESS_TOKEN)
    CacheStorage(DATA_DIR).save({"dataset_id": _FAKE_DATASET_ID}, StorageKey.META_SETTINGS)


def clear_meta_credentials() -> None:
    SecurityStorage().delete(StorageKey.META_ACCESS_TOKEN)
    CacheStorage(DATA_DIR).delete(StorageKey.META_SETTINGS)
