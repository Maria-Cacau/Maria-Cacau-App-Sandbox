"""Dublês do que é do app no ambiente de teste (`MC_ENVIRONMENT=test`): cofre e estado inicial. Só é importado
de dentro dos ramos `AppEnvironment.TEST`; em produção este pacote nunca é carregado.

Os da planilha, da Meta e do ViaCEP ficam em `maria_cacau_backend.testing`."""

from ._keyring import memory_keyring
from ._storage import clear_meta_credentials, seed_meta_credentials, seed_storage

__all__ = [
    'clear_meta_credentials',
    'memory_keyring',
    'seed_meta_credentials',
    'seed_storage',
]
