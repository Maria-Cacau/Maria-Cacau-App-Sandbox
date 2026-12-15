"""Comparação de dois prints.

Cenários:
- imagens iguais dizem que são iguais;
- imagens diferentes dizem a maior diferença de pixel, quantos pixels mudaram e a área que contém a mudança;
- tamanhos diferentes são reportados sem comparar pixels;
- arquivo que não abre é erro com instrução.
"""

from pathlib import Path

import pytest
from PIL import Image

from tools.driver.compare import compare
from tools.driver.protocol import DriverError


def save(path: Path, size: tuple[int, int] = (20, 10), paint: dict | None = None) -> str:
    image = Image.new("RGB", size, (10, 10, 10))
    for point, color in (paint or {}).items():
        image.putpixel(point, color)
    image.save(path)
    return str(path)


class TestCompare:
    def test_equal_images_are_the_same(self, tmp_path: Path):
        # When
        result = compare(save(tmp_path / "a.png"), save(tmp_path / "b.png"))

        # Then
        assert result == {"same": True, "size": [20, 10]}

    def test_different_images_report_the_largest_pixel_difference_and_the_changed_area(self, tmp_path: Path):
        # Given
        first = save(tmp_path / "a.png")
        second = save(tmp_path / "b.png", paint={(3, 2): (110, 10, 10), (7, 5): (10, 10, 40)})

        # When
        result = compare(first, second)

        # Then
        assert result == {"same": False, "size": [20, 10], "max_diff": 100, "changed_pixels": 2, "area": [3, 2, 8, 6]}

    def test_different_sizes_are_reported_without_comparing_pixels(self, tmp_path: Path):
        # When
        result = compare(save(tmp_path / "a.png"), save(tmp_path / "b.png", size=(30, 10)))

        # Then
        assert result == {"same": False, "sizes": [[20, 10], [30, 10]]}

    def test_a_file_that_does_not_open_is_an_error(self, tmp_path: Path):
        # When / Then
        with pytest.raises(DriverError, match="Não consegui abrir"):
            compare(save(tmp_path / "a.png"), str(tmp_path / "nao-existe.png"))
