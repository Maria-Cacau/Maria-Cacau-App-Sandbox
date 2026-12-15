"""Monta o site de ajuda em `build/docs-site/site`: `python -m tools.docs_site`."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from .check import broken_links, gone_codes, missing_help, unfinished
from .content import Site, load, picture
from .errors import Errors, load_errors
from .news import load_news
from .page import PageReader
from .render import render

_HERE = Path(__file__).parent
_REPO = _HERE.parents[1]
_BUILD = _REPO / "build" / "docs-site"
_ATTEMPTS = 4
# Endereço inteiro: o GitHub mostra a página de erro em qualquer pasta, onde um link relativo quebra.
_PUBLISHED_BASE = "/Maria-Cacau-App/"
_WIKI = "https://github.com/Maria-Cacau/Maria-Cacau-App.wiki.git"
_LOCAL_WIKI = "DOCS_WIKI"


def _wiki() -> Path:
    """Textos e imagens da wiki: a pasta de `DOCS_WIKI`, para ver antes de publicar, ou um clone."""
    local = os.environ.get(_LOCAL_WIKI)
    wiki = Path(local) if local else _BUILD / "wiki"
    if not local:
        subprocess.run(
            ["git", "clone", "-q", "--depth=1", _WIKI, str(wiki)], check=True
        )
    return wiki


def _write_page(folder: Path, name: str, title: str, body: str) -> None:
    """Grava a página para o Zensical; linha em branco faria o Markdown quebrar o HTML."""
    body = re.sub(r"\n\s*\n", "\n", body)
    (folder / f"{name}.md").write_text(
        f"---\ntitle: {json.dumps(title, ensure_ascii=False)}\ntemplate: shell.html\n"
        f"page_name: {name}\n---\n\n<div>\n{body}\n</div>\n",
        encoding="utf-8",
    )


def _write_sources(
    site: Site, errors: Errors, wiki: Path, pages: Path, theme: Path
) -> None:
    images = wiki / "images"
    pages.mkdir(parents=True)
    theme.mkdir(parents=True)
    shutil.copytree(_HERE / "theme", pages, dirs_exist_ok=True)
    shutil.copytree(images, pages / "img")
    for name, base in (("shell.html", ""), ("404.html", _PUBLISHED_BASE)):
        shell = render("shell.html", site, not_found_base=base)
        (theme / name).write_text(shell, encoding="utf-8")
    _write_page(pages, "index", site.name, render("home.html", site))
    reader = PageReader(wiki / "docs", images, errors)
    for page in [*site.first_steps, *site.features]:
        if page.pending:
            continue
        body = render("feature.html", site, page=page, content=reader.read(page.name))
        _write_page(pages, page.name, site.title_of(page.name), body)
    news = render("news.html", site, versions=load_news(wiki / "docs", reader))
    _write_page(pages, "novidades", site.title_of("novidades"), news)
    errors_page = render(
        "errors.html",
        site,
        errors=errors,
        version_picture=picture(images, "version.png"),
    )
    _write_page(pages, "erros", site.title_of("erros"), errors_page)


def _config(site: Site) -> dict:
    return {
        "site_name": site.name,
        "use_directory_urls": False,
        "theme": {"language": "pt-BR", "custom_dir": "theme", "font": False},
        "plugins": [],
    }


def _build(config: Path, pages: Path, output: Path) -> None:
    """Roda o Zensical e confere os arquivos: ele pode terminar com sucesso deixando páginas vazias."""
    for _ in range(_ATTEMPTS):
        subprocess.run(
            [sys.executable, "-m", "zensical", "build", "-f", str(config), "--strict"],
            check=True,
        )
        missing = unfinished(pages, output)
        if not missing:
            return
        print(f"Unfinished files, building again: {', '.join(missing)}", flush=True)
    sys.exit("The site could not be built whole")


def main() -> None:
    """Escreve as páginas, monta o site e confere os links."""
    shutil.rmtree(_BUILD, ignore_errors=True)
    wiki = _wiki()
    docs = wiki / "docs"
    site = load(docs, wiki / "images", _REPO / "pyproject.toml")
    errors = load_errors(docs)
    app = _REPO / "maria_cacau"
    if missing := missing_help(site, errors, app):
        sys.exit("\n".join(missing))
    if gone := gone_codes(errors, app):
        print(f"Explained codes this app does not have: {', '.join(gone)}")
    pages, output = _BUILD / "pages", _BUILD / "site"
    _write_sources(site, errors, wiki, pages, _BUILD / "theme")
    config = _BUILD / "mkdocs.yml"
    config.write_text(
        json.dumps(_config(site) | {"docs_dir": "pages"}, ensure_ascii=False),
        encoding="utf-8",
    )
    _build(config, pages, output)
    pending = {page.file for page in site.pages.values() if page.pending}
    broken = broken_links(output, pending)
    if broken:
        sys.exit("Broken links:\n" + "\n".join(broken))
    if pending:
        print(f"Pages still to write: {', '.join(sorted(pending))}")


if __name__ == "__main__":
    main()
