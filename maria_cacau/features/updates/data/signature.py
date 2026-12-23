"""Assinatura Ed25519 do manifesto: prova que a versão foi publicada por quem tem a chave privada."""

import base64
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from ..constants import PUBLIC_KEYS

_FIELD = 'signature'


def is_signed(manifest: dict) -> bool:
    """Verdadeiro se alguma das chaves do app assinou todos os outros campos do manifesto."""
    try:
        signature = base64.b64decode(manifest[_FIELD], validate=True)
    except (KeyError, TypeError, ValueError):
        return False
    fields = {key: value for key, value in manifest.items() if key != _FIELD}
    # Os bytes exatos que a release assina: chaves em ordem, sem espaços, acentos preservados.
    message = json.dumps(fields, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()
    return any(_matches(key, signature, message) for key in PUBLIC_KEYS)


def _matches(public_key: str, signature: bytes, message: bytes) -> bool:
    try:
        Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key)).verify(signature, message)
    except InvalidSignature:
        return False
    return True
