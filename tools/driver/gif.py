"""Monta o GIF a partir dos quadros da gravação e confere o alvo de tamanho e duração."""

from pathlib import Path
from typing import Any

from PIL import Image

from .protocol import DriverError

MAX_WIDTH = 800
MAX_BYTES = 5 * 1024 * 1024
MAX_SECONDS = 20.0


def write(frames: list[dict[str, Any]], target: Path) -> dict[str, Any]:
    """Grava o GIF de `frames` (`file` e `ms`) em `target`. Devolve tamanho, duração e os avisos de quando
    passou de `MAX_WIDTH` px, `MAX_BYTES` ou `MAX_SECONDS`."""
    if not frames:
        raise DriverError("A gravação não tem quadros.")
    images = [Image.open(frame["file"]).convert("RGB") for frame in frames]
    images[0].save(
        target, save_all=True, append_images=images[1:], duration=[frame["ms"] for frame in frames],
        loop=0, optimize=False,
    )
    seconds = sum(frame["ms"] for frame in frames) / 1000
    size = target.stat().st_size
    warnings = []
    if images[0].width > MAX_WIDTH:
        warnings.append(f"largura {images[0].width}px, acima de {MAX_WIDTH}px")
    if size > MAX_BYTES:
        warnings.append(f"{size / 1024 / 1024:.1f} MB, acima de {MAX_BYTES // 1024 // 1024} MB")
    if seconds > MAX_SECONDS:
        warnings.append(f"{seconds:.1f} s, acima de {MAX_SECONDS:.0f} s")
    return {"path": str(target), "bytes": size, "seconds": round(seconds, 1), "frames": len(frames),
            "size": list(images[0].size), "warnings": warnings}
