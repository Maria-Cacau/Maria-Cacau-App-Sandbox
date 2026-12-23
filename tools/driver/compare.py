"""Comparação de dois prints: iguais, ou a maior diferença de pixel e a área que mudou."""

from pathlib import Path
from typing import Any

from PIL import Image, ImageChops

from .protocol import DriverError


def _open(path: str) -> Image.Image:
    try:
        return Image.open(Path(path)).convert("RGB")
    except OSError:
        raise DriverError(f"Não consegui abrir {path}. Confira o caminho e se é uma imagem.") from None


def compare(first: str, second: str) -> dict[str, Any]:
    """`same`, e quando diferem: `max_diff` (0 a 255, por canal), `changed_pixels` e `area` (esquerda, topo,
    direita, baixo) que contém tudo o que mudou. Tamanhos diferentes são reportados sem comparar pixels."""
    a, b = _open(first), _open(second)
    if a.size != b.size:
        return {"same": False, "sizes": [list(a.size), list(b.size)]}
    difference = ImageChops.difference(a, b)
    area = difference.getbbox()
    if area is None:
        return {"same": True, "size": list(a.size)}
    changed = difference.convert("L").point(lambda value: 255 if value else 0).histogram()[255]
    return {
        "same": False, "size": list(a.size), "max_diff": max(high for _, high in difference.getextrema()),
        "changed_pixels": changed, "area": list(area),
    }
