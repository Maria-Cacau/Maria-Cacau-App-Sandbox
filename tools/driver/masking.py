"""Máscara de segredos para tudo que o driver mostra ou grava: listagens, detalhes, `--save`, `--json`.

O driver vai conviver com dados reais, então o segredo nunca sai do processo do app: o que se guarda do
tráfego já é a versão mascarada."""

import json
from typing import Any

MASK = "[mascarado]"
_SECRET_FRAGMENTS = (
    "password", "passwd", "senha", "secret", "token", "credential", "credencial", "certificate",
    "certificado", "privatekey", "apikey", "accesskey", "authorization", "cookie",
)
_WHOLE_BODY_PATHS = ("/auth",)
_PRIVATE_KEY_MARK = "-----BEGIN"


def is_secret_name(name: str) -> bool:
    """O nome de campo, cabeçalho ou parâmetro indica credencial, chave privada ou token."""
    normalized = "".join(char for char in name.lower() if char.isalnum())
    return any(fragment in normalized for fragment in _SECRET_FRAGMENTS)


def hides_whole_body(path: str) -> bool:
    """Rotas cujo corpo, no pedido e na resposta, carrega a credencial e nunca é mostrado."""
    return any(path == prefix or path.startswith(prefix + "/") for prefix in _WHOLE_BODY_PATHS)


def mask_value(value: Any) -> Any:
    """Cópia do valor JSON com o conteúdo dos campos secretos trocado por `MASK`, em qualquer nível."""
    if isinstance(value, dict):
        return {
            key: MASK if is_secret_name(str(key)) else mask_value(item) for key, item in value.items()
        }
    if isinstance(value, list):
        return [mask_value(item) for item in value]
    if isinstance(value, str) and _PRIVATE_KEY_MARK in value:
        return MASK
    return value


def mask_mapping(mapping: dict[str, Any] | None) -> dict[str, Any]:
    """Cabeçalhos ou parâmetros de query: o valor dos nomes secretos vira `MASK`."""
    return {} if not mapping else {
        key: MASK if is_secret_name(str(key)) else mask_value(value) for key, value in mapping.items()
    }


def mask_body(path: str, body: Any) -> Any:
    """Corpo de pedido já decodificado (objeto JSON ou nada)."""
    if body is None:
        return None
    return MASK if hides_whole_body(path) else mask_value(body)


def mask_raw(path: str, raw: bytes) -> tuple[Any, bool]:
    """Corpo de resposta em bytes: devolve (valor mascarado, é JSON). Texto que não é JSON volta como
    string; corpo vazio, como `None`."""
    if not raw:
        return None, False
    if hides_whole_body(path):
        return MASK, False
    try:
        return mask_value(json.loads(raw)), True
    except ValueError:
        text = raw.decode("utf-8", errors="replace")
        return (MASK if _PRIVATE_KEY_MARK in text else text), False
