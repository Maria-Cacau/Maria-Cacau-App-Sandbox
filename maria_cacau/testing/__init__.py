"""Dublês do ambiente de teste (`MC_ENVIRONMENT=test`). Só é importado de dentro dos ramos
`AppEnvironment.TEST`; em produção este pacote nunca é carregado."""

from ._faults import fail_next_connect, fail_next_read, reset_faults
from ._keyring import memory_keyring
from ._meta import (fail_next_meta_post, fake_meta_post, meta_error_response,
                    received_meta_events, reset_meta_post)
from ._sheets import create_sheets_client
from ._storage import (clear_meta_credentials, seed_meta_credentials,
                       seed_storage)

__all__ = [
    'clear_meta_credentials',
    'create_sheets_client',
    'fail_next_connect',
    'fail_next_meta_post',
    'fail_next_read',
    'fake_meta_post',
    'memory_keyring',
    'meta_error_response',
    'received_meta_events',
    'reset_faults',
    'reset_meta_post',
    'seed_meta_credentials',
    'seed_storage',
]
