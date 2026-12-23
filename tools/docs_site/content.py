"""Lê `docs/site.yml`, da wiki: as páginas do site e os textos da página inicial."""

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from PIL import Image


@dataclass(frozen=True)
class Picture:
    """Imagem da wiki, com o tamanho real."""

    file: str
    width: int
    height: int


@dataclass(frozen=True)
class Page:
    """Página do site, como aparece no menu, na busca e na página inicial."""

    name: str
    title: str
    summary: str
    step_title: str
    picture: Picture | None
    pending: bool

    @property
    def file(self) -> str:
        """Arquivo da página no site publicado."""
        return f"{self.name}.html"


@dataclass(frozen=True)
class Site:
    """Tudo o que as páginas precisam saber do site."""

    opening: str
    search_examples: list[str]
    pages: dict[str, Page]
    first_steps: list[Page]
    features: list[Page]
    year: str
    company: str
    name: str = field(default="MC App")

    def title_of(self, page: str) -> str:
        """Título da aba do navegador."""
        return f"{self.pages[page].title} | {self.name}"


def picture(images: Path, file: str) -> Picture:
    """Imagem `file` da pasta `images`, medida no arquivo."""
    with Image.open(images / file) as image:
        return Picture(f"img/{file}", *image.size)


def load(docs: Path, images: Path, project: Path) -> Site:
    """Lê o site de `docs`; o ano e a empresa vêm do `pyproject.toml`, como no app."""
    app = tomllib.loads(project.read_text(encoding="utf-8"))["tool"]["maria-cacau"]
    data = yaml.safe_load((docs / "site.yml").read_text(encoding="utf-8"))
    pages = {
        name: Page(
            name=name,
            title=page["titulo"],
            summary=page["resumo"],
            step_title=page.get("titulo_na_etapa", page["titulo"]),
            picture=picture(images, page["imagem"]) if "imagem" in page else None,
            pending=name in data["pendentes"],
        )
        for name, page in data["paginas"].items()
    }
    return Site(
        opening=data["abertura"],
        search_examples=data["exemplos_de_busca"],
        pages=pages,
        first_steps=[pages[name] for name in data["primeira_vez"]],
        features=[pages[name] for name in data["funcionalidades"]],
        year=app["year"],
        company=app["company"],
    )
