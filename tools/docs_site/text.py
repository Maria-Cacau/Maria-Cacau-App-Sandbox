"""Markdown de uma linha e âncoras."""

import re

import markdown
from markupsafe import Markup


def inline(text: str) -> Markup:
    """`text` em HTML, sem o parágrafo em volta."""
    return Markup(
        re.sub(r"^<p>(.*)</p>$", r"\1", markdown.markdown(text), flags=re.DOTALL)
    )


def slug(text: str) -> str:
    """Âncora de um título: minúsculas, com hífen no lugar de espaço e pontuação."""
    return re.sub(r"\W+", "-", text.lower()).strip("-")
