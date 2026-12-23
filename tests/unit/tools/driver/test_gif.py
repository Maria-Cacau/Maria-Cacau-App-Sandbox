"""Montagem do GIF a partir dos quadros gravados.

Cenários:
- cada quadro vira um quadro do GIF com a duração pedida, e o resultado diz quadros, tamanho e duração;
- passar de 20 s, de 5 MB ou de 800 px de largura gera um aviso, sem recusar o arquivo;
- sem quadros é erro.
"""

from pathlib import Path

import pytest
from PIL import Image

from tools.driver import gif
from tools.driver.protocol import DriverError


def frame(folder: Path, name: str, color: tuple[int, int, int], ms: int, width: int = 100) -> dict:
    path = folder / f"{name}.png"
    Image.new("RGB", (width, 60), color).save(path)
    return {"file": str(path), "ms": ms}


class TestWrite:
    def test_writes_one_gif_frame_per_recorded_frame_with_its_duration(self, tmp_path: Path):
        # Given
        frames = [frame(tmp_path, "a", (255, 0, 0), 500), frame(tmp_path, "b", (0, 0, 255), 1000)]

        # When
        result = gif.write(frames, tmp_path / "saida.gif")

        # Then
        saved = Image.open(tmp_path / "saida.gif")
        assert saved.n_frames == 2
        assert saved.info["duration"] == 500
        saved.seek(1)
        assert saved.info["duration"] == 1000
        assert (result["frames"], result["seconds"], result["size"], result["warnings"]) == (2, 1.5, [100, 60], [])

    def test_warns_when_over_the_seconds_size_and_width_targets(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        # Given
        monkeypatch.setattr(gif, "MAX_BYTES", 1)
        frames = [frame(tmp_path, "a", (255, 0, 0), 21_000, width=900)]

        # When
        result = gif.write(frames, tmp_path / "saida.gif")

        # Then
        assert len(result["warnings"]) == 3
        assert any("21.0 s" in warning for warning in result["warnings"])
        assert any("900px" in warning for warning in result["warnings"])
        assert any("MB" in warning for warning in result["warnings"])

    def test_without_frames_is_an_error(self, tmp_path: Path):
        # When / Then
        with pytest.raises(DriverError, match="quadros"):
            gif.write([], tmp_path / "saida.gif")
