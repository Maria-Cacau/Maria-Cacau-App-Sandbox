"""Lê uma página de `docs`: as seções, os passos, os prints e os avisos."""

import re
from dataclasses import dataclass
from html import unescape
from pathlib import Path

import markdown
import yaml
from markupsafe import Markup

from .content import picture
from .errors import Errors
from .render import macro
from .text import inline, slug

_SECTION = re.compile(r"^## (?P<title>.+?)(?: \{(?P<marks>[^}]+)\})?$", re.MULTILINE)
_STEP = re.compile(r"^### (?:(?P<number>\d+)\. )?(?P<title>.+)$", re.MULTILINE)
_NOTE = re.compile(
    r'^!!! (?P<kind>info|alerta) "(?P<title>.+?)"\n(?P<body>(?:(?: {4}.*)?\n)*)',
    re.MULTILINE,
)
_SHOT = re.compile(r"^!\[(?P<alt>.*?)\]\((?P<file>.+?)\)$", re.MULTILINE)
_ERRORS = re.compile(r"^erros: (?P<names>.+)$", re.MULTILINE)
_MARKS = {"faixa", "indice", "ao-lado"}
_SITUATIONS = {"ok": "check", "alerta": "alert", "parado": "stopped"}


@dataclass(frozen=True)
class Step:
    """Passo numerado, ou um bloco com título quando não tem número."""

    number: str
    title: str
    body: Markup


@dataclass(frozen=True)
class Section:
    """Seção da página; `marks` diz onde ela fica e `figure` é o print abaixo da faixa."""

    title: str
    marks: frozenset[str]
    body: Markup
    notes: Markup
    figure: Markup
    steps: list[Step]

    @property
    def anchor(self) -> str:
        """Âncora da seção."""
        return slug(self.title)

    @property
    def in_band(self) -> bool:
        """Se fica na faixa de duas colunas, abaixo do título da página."""
        return "faixa" in self.marks

    @property
    def in_index(self) -> bool:
        """Se aparece em "Nesta página"."""
        return not self.in_band or "indice" in self.marks

    @property
    def beside(self) -> bool:
        """Se os avisos ficam em uma coluna ao lado do texto."""
        return "ao-lado" in self.marks


@dataclass(frozen=True)
class Content:
    """Conteúdo de uma página."""

    opening: Markup
    sections: list[Section]


class PageReader:
    """Converte o Markdown de `docs`, com os prints de `images` e as mensagens de `errors`."""

    def __init__(self, docs: Path, images: Path, errors: Errors) -> None:
        self._docs = docs
        self._images = images
        self._errors = errors

    def read(self, name: str) -> Content:
        """Lê a página `name`."""
        text = (self._docs / f"{name}.md").read_text(encoding="utf-8")
        _, header, body = text.split("---\n", 2)
        start, *pieces = _split(_SECTION, body)
        if start[1].strip():
            raise ValueError(f"{name}.md has text before the first section")
        return Content(
            opening=inline(yaml.safe_load(header)["abertura"]),
            sections=[self._section(name, found, text) for found, text in pieces],
        )

    def _section(self, page: str, found: re.Match, text: str) -> Section:
        marks = frozenset((found["marks"] or "").split())
        if unknown := marks - _MARKS:
            raise ValueError(f"{page}.md has an unknown mark: {', '.join(unknown)}")
        (_, start), *steps = _split(_STEP, text)
        notes = figure = Markup()
        if "ao-lado" in marks:
            notes = Markup().join(self._note(note) for note in _NOTE.finditer(start))
            start = _NOTE.sub("", start)
        if {"faixa", "ao-lado"} <= marks:
            figure, start = self.take_shots(start)
        return Section(
            title=found["title"],
            marks=marks,
            body=self.html(start),
            notes=notes,
            figure=figure,
            steps=[
                Step(step["number"] or "", step["title"], self.html(body))
                for step, body in steps
            ],
        )

    def take_shots(self, text: str) -> tuple[Markup, str]:
        """Os prints de `text`, e o texto sem eles."""
        shots = Markup().join(self._shot(found) for found in _SHOT.finditer(text))
        return shots, _SHOT.sub("", text)

    def html(self, text: str) -> Markup:
        """Markdown convertido, com os avisos, prints e tabelas de erro."""
        text = _NOTE.sub(self._note, text.strip("\n") + "\n")
        text = _SHOT.sub(self._shot, text)
        text = _ERRORS.sub(self._error_table, text)
        return Markup(_dress(markdown.markdown(text, extensions=["tables"])))

    def _note(self, found: re.Match) -> Markup:
        body = re.sub(r"^ {4}", "", found["body"], flags=re.MULTILINE)
        return macro("note.html", "note")(
            found["kind"], found["title"], self.html(body)
        )

    def _shot(self, found: re.Match) -> Markup:
        image = picture(self._images, found["file"])
        return _one_line(macro("shot.html", "shot")(image, found["alt"]))

    def _error_table(self, found: re.Match) -> Markup:
        errors = self._errors.pick(found["names"])
        return _one_line(macro("error_table.html", "error_table")(errors))


def _split(pattern: re.Pattern, text: str) -> list[tuple[re.Match | None, str]]:
    """Pedaços de `text`: o que vem antes do primeiro título e o que vem depois de cada um."""
    found = list(pattern.finditer(text))
    ends = [match.start() for match in found] + [len(text)]
    pieces: list[tuple[re.Match | None, str]] = [(None, text[: ends[0]])]
    for match, end in zip(found, ends[1:], strict=True):
        pieces.append((match, text[match.end() : end]))
    return pieces


def _one_line(html: Markup) -> Markup:
    """HTML sem quebra de linha, para o Markdown tratar como um bloco só."""
    return Markup(re.sub(r"\s*\n\s*", "", html))


def _icon(name: str) -> str:
    return macro("icons.html", "icon")(name)


def _dress(html: str) -> str:
    """Dá às listas e tabelas do Markdown as classes do protótipo."""
    html = re.sub(r"<ul>(.*?)</ul>", _list, html, flags=re.DOTALL)
    html = re.sub(
        r"<ol>(.*?)</ol>",
        lambda found: '<ol class="passos">' + _wrap_items(found[1]) + "</ol>",
        html,
        flags=re.DOTALL,
    )
    return re.sub(r"<table>.*?</table>", _table, html, flags=re.DOTALL)


def _wrap_items(items: str) -> str:
    return items.replace("<li>", "<li><span>").replace("</li>", "</span></li>")


def _list(found: re.Match) -> str:
    """Lista comum, ou de conferência quando os itens começam com `[ ]`."""
    if "<li>[ ] " in found[1]:
        items = _wrap_items(found[1].replace("<li>[ ] ", "<li>"))
        items = items.replace("<li>", f"<li>{_icon('check')}")
        return f'<ul class="confere">{items}</ul>'
    return f'<ul class="lista">{found[1]}</ul>'


def _table(found: re.Match) -> str:
    """Tabela com a primeira coluna como título; `(ok)`, `(alerta)` e `(parado)` viram a cor da situação."""
    rows = [
        re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.DOTALL)
        for row in re.findall(r"<tr>(.*?)</tr>", found[0], re.DOTALL)
    ]
    header, *body = rows
    situation = re.compile(r"^\((ok|alerta|parado)\) (.*)$", re.DOTALL)
    is_situation = bool(situation.match(body[0][0]))
    lines = []
    for first, *others in body:
        if is_situation:
            color, text = situation.match(first).groups()
            icon = _icon(_SITUATIONS[color])
            first = f'<span class="sit-n sit-{color}">{icon}<span>{text}</span></span>'
        cells = "".join(
            f"<td>{cell}</td>"
            if is_situation
            else f'<td data-l="{unescape(label)}">{cell}</td>'
            for label, cell in zip(header[1:], others, strict=True)
        )
        lines.append(f'<tr><th scope="row">{first}</th>{cells}</tr>')
    head = "".join(f'<th scope="col">{label}</th>' for label in header)
    return (
        f'<div class="tab{" sit" if is_situation else ""}"><table><thead><tr>{head}</tr></thead>'
        f"<tbody>{''.join(lines)}</tbody></table></div>"
    )
