"""Meta no modo real: nada é enviado e o token, que mora no chaveiro ou na pasta, nem é lido."""

from maria_cacau_backend.features.orders.subfeatures.conversion.meta import (
    MetaRepository,
)

from .patching import Patches
from .real_errors import MetaSendRefusedError


def _refuse(*_args, **_kwargs):
    raise MetaSendRefusedError()


def install(patches: Patches) -> None:
    for name in ("ensure_configured", "send_event", "_credentials"):
        patches.set(MetaRepository, name, _refuse)
