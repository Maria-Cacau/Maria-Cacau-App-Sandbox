"""Chave de teste para assinar manifestos como a release faz. A chave real nunca entra nos testes."""

import base64
import json

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

_KEY = Ed25519PrivateKey.from_private_bytes(bytes(range(32)))

TEST_PUBLIC_KEY = base64.b64encode(_KEY.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).decode()


def signed(manifest: dict) -> dict:
    """O mesmo manifesto com a assinatura dos campos que ele tem."""
    message = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return {**manifest, "signature": base64.b64encode(_KEY.sign(message)).decode()}
