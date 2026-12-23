"""Chaves de storage lidas por mais de um consumidor — o front grava e o backend lê a mesma chave."""

from enum import StrEnum


class StorageKey(StrEnum):
    GOOGLE_CREDENTIALS      = "google-credentials"      # SecurityStorage — JSON da service account
    GOOGLE_CREDENTIALS_FILE = "google-credentials-file" # CacheStorage — nome do arquivo escolhido
    SHEETS                  = "sheets"                  # CacheStorage — [{"nome", "sheet_id"}]
    META_ACCESS_TOKEN       = "meta-access-token"       # SecurityStorage — segredo
    META_SETTINGS           = "meta-settings"           # CacheStorage — {"dataset_id", "test_event_code"}
    ACTIVE_SHEET            = "active-sheet"            # CacheStorage — sheet_id em uso; "" = planilha em uso removida
