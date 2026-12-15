"""Scenarios of tools/docs_site/check.py:

- A whole site has nothing unfinished
- An empty page, a page cut in the middle and an image of another size are unfinished
- Links to pages, images and anchors that exist are fine
- A link to a page, an image or an anchor that does not exist is broken
- A link to a pending page and an external link are not checked
"""

import pytest

from tools.docs_site.check import broken_links, unfinished

_HOME = (
    '<html><body id="top"><a href="produtos.html#como-consultar">Produtos</a>'
    '<a href="#top">Topo</a><img src="img/a.png"></body></html>\n'
)
_PRODUCTS = '<html><h2 id="como-consultar">Como consultar</h2></html>\n'


@pytest.fixture
def folders(tmp_path):
    pages, output = tmp_path / "pages", tmp_path / "site"
    for folder in (pages, output):
        (folder / "img").mkdir(parents=True)
        (folder / "img/a.png").write_bytes(b"image")
    for name, html in (("index", _HOME), ("produtos", _PRODUCTS)):
        (pages / f"{name}.md").write_text("text", encoding="utf-8")
        (output / f"{name}.html").write_text(html, encoding="utf-8")
    return pages, output


class TestUnfinished:
    def test_a_whole_site_has_nothing_unfinished(self, folders):
        # When / Then
        assert unfinished(*folders) == []

    def test_empty_cut_and_different_files_are_unfinished(self, folders):
        # Given
        _, output = folders
        (output / "index.html").write_text("", encoding="utf-8")
        (output / "produtos.html").write_text("<html><h2", encoding="utf-8")
        (output / "img/a.png").write_bytes(b"ima")
        # When / Then
        assert unfinished(*folders) == ["img/a.png", "index.md", "produtos.md"]


class TestBrokenLinks:
    def test_links_that_exist_are_fine(self, folders):
        # When / Then
        assert broken_links(folders[1], pending=set()) == []

    @pytest.mark.parametrize(
        "target", ["entregas.html", "img/b.png", "produtos.html#outra", "#outra"]
    )
    def test_a_link_to_nowhere_is_broken(self, folders, target):
        # Given
        _, output = folders
        (output / "index.html").write_text(f'<a href="{target}">x</a>', "utf-8")
        # When / Then
        assert broken_links(output, pending=set()) == [f"index.html -> {target}"]

    @pytest.mark.parametrize(
        "target", ["meta.html", "meta.html#como-enviar", "https://github.com/x"]
    )
    def test_pending_and_external_links_are_not_checked(self, folders, target):
        # Given
        _, output = folders
        (output / "index.html").write_text(f'<a href="{target}">x</a>', "utf-8")
        # When / Then
        assert broken_links(output, pending={"meta.html"}) == []
