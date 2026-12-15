"""Lê `docs/novidades`, da wiki: um arquivo por versão do app, com o que mudou nela."""

from dataclasses import dataclass
from pathlib import Path

import yaml
from markupsafe import Markup

from .page import PageReader


@dataclass(frozen=True)
class Novelty:
    """O que mudou, com o print ao lado."""

    title: str
    body: Markup
    figure: Markup


@dataclass(frozen=True)
class Version:
    """Versão do app; `text` é para a que não tem novidade com print."""

    number: str
    date: str
    text: Markup
    novelties: list[Novelty]


def load_news(docs: Path, reader: PageReader) -> list[Version]:
    """As versões, da mais nova para a mais antiga."""
    files = sorted(
        (docs / "novidades").glob("*.md"),
        key=lambda file: [int(part) for part in file.stem.split(".")],
        reverse=True,
    )
    return [_version(file, reader) for file in files]


def _version(file: Path, reader: PageReader) -> Version:
    _, header, body = file.read_text(encoding="utf-8").split("---\n", 2)
    start, *pieces = body.split("\n## ")
    novelties = []
    for piece in pieces:
        title, _, text = piece.partition("\n")
        figure, text = reader.take_shots(text)
        novelties.append(Novelty(title, reader.html(text), figure))
    return Version(
        number=file.stem,
        date=str(yaml.safe_load(header)["data"]),
        text=reader.html(start),
        novelties=novelties,
    )
