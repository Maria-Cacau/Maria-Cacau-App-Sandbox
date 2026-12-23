"""Scenarios of tools/docs_site/content.py:

- The first steps and the features keep the order of the file
- A picture keeps its real size, and a page without one has none
- A title can be different in the first steps
- A page still to write is marked as pending
- The year and the company come from the pyproject.toml
"""

import pytest
from PIL import Image

from tools.docs_site.content import load

_SITE = """
abertura: O que o app faz.
exemplos_de_busca: [DS11]
paginas:
  entregas: {titulo: Entregas, resumo: Do dia}
  instalar: {titulo: Instalar e atualizar, titulo_na_etapa: Instalar, resumo: Baixar}
  produtos: {titulo: Produtos, resumo: Do período, imagem: products.png}
primeira_vez: [instalar]
funcionalidades: [produtos, entregas]
pendentes: [instalar]
"""


@pytest.fixture
def site(tmp_path):
    (tmp_path / "site.yml").write_text(_SITE, encoding="utf-8")
    Image.new("RGB", (1240, 800)).save(tmp_path / "products.png")
    project = tmp_path / "pyproject.toml"
    project.write_text(
        '[tool.maria-cacau]\nyear = "2031"\ncompany = "Outra"\n', encoding="utf-8"
    )
    return load(tmp_path, tmp_path, project)


class TestLoad:
    def test_the_lists_keep_the_order_of_the_file(self, site):
        # When / Then
        assert [page.name for page in site.first_steps] == ["instalar"]
        assert [page.name for page in site.features] == ["produtos", "entregas"]

    def test_a_picture_keeps_its_real_size(self, site):
        # Given
        picture = site.pages["produtos"].picture
        # When / Then
        assert (picture.width, picture.height) == (1240, 800)
        assert site.pages["entregas"].picture is None

    def test_a_title_can_be_different_in_the_first_steps(self, site):
        # Given
        install = site.pages["instalar"]
        # When / Then
        assert (install.title, install.step_title) == (
            "Instalar e atualizar",
            "Instalar",
        )
        assert site.pages["produtos"].step_title == "Produtos"

    def test_a_page_still_to_write_is_pending(self, site):
        # When
        pending = [page.name for page in site.pages.values() if page.pending]
        # Then
        assert pending == ["instalar"]

    def test_the_year_and_the_company_come_from_the_project(self, site):
        # When / Then
        assert (site.year, site.company) == ("2031", "Outra")
