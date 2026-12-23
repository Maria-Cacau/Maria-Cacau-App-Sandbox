"""Public test doubles of the external services this module calls, for the consumers' tests."""

from ._faults import fail_next_connect, fail_next_read, reset_faults
from ._meta import (
    fail_next_meta_post,
    fake_meta_post,
    meta_error_response,
    received_meta_events,
    reset_meta_post,
)
from ._sheets import create_sheets_client
from ._viacep import (
    fail_next_viacep_get,
    fake_viacep_get,
    reset_viacep_get,
    viacep_response,
)

__all__ = [
    "create_sheets_client",
    "fail_next_connect",
    "fail_next_meta_post",
    "fail_next_read",
    "fail_next_viacep_get",
    "fake_meta_post",
    "fake_viacep_get",
    "meta_error_response",
    "received_meta_events",
    "reset_faults",
    "reset_meta_post",
    "reset_viacep_get",
    "viacep_response",
]
