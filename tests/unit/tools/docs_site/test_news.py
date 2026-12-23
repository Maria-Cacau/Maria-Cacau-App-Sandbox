"""Scenarios of tools/docs_site/news.py:

- The versions come from the newest to the oldest, by number and not by text
- Each `##` is a novelty, with the picture out of the text
- A version without novelties has only text
"""

import pytest
from PIL import Image

from tools.docs_site.errors import Errors
from tools.docs_site.news import load_news
from tools.docs_site.page import PageReader


@pytest.fixture
def load(tmp_path):
    folder = tmp_path / "novidades"
    folder.mkdir()
    Image.new("RGB", (1240, 800)).save(tmp_path / "meta.png")

    def build(**files):
        for number, body in files.items():
            name = number.strip("v").replace("_", ".")
            (folder / f"{name}.md").write_text(
                f"---\ndata: 25/08/2026\n---\n\n{body}\n", encoding="utf-8"
            )
        return load_news(tmp_path, PageReader(tmp_path, tmp_path, Errors([], {})))

    return build


class TestLoadNews:
    def test_the_newest_version_comes_first(self, load):
        # When
        versions = load(v6_2_0="a", v6_10_0="b", v5_1_0="c")
        # Then
        assert [version.number for version in versions] == ["6.10.0", "6.2.0", "5.1.0"]

    def test_each_heading_is_a_novelty_with_the_picture_apart(self, load):
        # When
        (version,) = load(
            v6_0_0="## Meta\n\n[Como](meta.html)\n\n![Enviado](meta.png)\n\n## Produtos\n\nPor dia."
        )
        # Then
        meta, products = version.novelties
        assert (version.date, version.text) == ("25/08/2026", "")
        assert (meta.title, products.title) == ("Meta", "Produtos")
        assert meta.body == '<p><a href="meta.html">Como</a></p>'
        assert 'alt="Enviado"' in meta.figure
        assert (products.body, products.figure) == ("<p>Por dia.</p>", "")

    def test_a_version_without_novelties_has_only_text(self, load):
        # When
        (version,) = load(v5_1_0="Itens de **Outro** aparecem")
        # Then
        assert version.text == "<p>Itens de <strong>Outro</strong> aparecem</p>"
        assert version.novelties == []
