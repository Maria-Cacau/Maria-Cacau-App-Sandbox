"""Lê `docs/erros.yml`, da wiki: as mensagens de erro do app e o que fazer em cada uma."""

import html
import re
from dataclasses import dataclass
from pathlib import Path

import yaml
from markupsafe import Markup

from .text import inline, slug


@dataclass(frozen=True)
class ErrorMessage:
    """Mensagem que aparece no app; `code` é como ela mostra os códigos, se tiver."""

    message: str
    codes: tuple[str, ...]
    prefix: str
    action: Markup

    @property
    def code(self) -> str:
        """Os códigos como aparecem na página."""
        if self.prefix:
            return f"Código que começa com {self.prefix}"
        label = "Códigos" if len(self.codes) > 1 else "Código"
        return f"{label} {', '.join(self.codes)}" if self.codes else ""

    @property
    def search(self) -> str:
        """Tudo o que a busca compara."""
        action = html.unescape(re.sub("<[^>]*>", "", self.action))
        return " ".join([self.message, *self.codes, self.prefix, action])


@dataclass(frozen=True)
class ErrorGroup:
    """Mensagens de um assunto."""

    name: str
    note: str
    errors: list[ErrorMessage]

    @property
    def anchor(self) -> str:
        """Âncora do grupo na página."""
        return slug(self.name)


@dataclass(frozen=True)
class Errors:
    """Todas as mensagens, e os códigos que nunca chegam à tela com o motivo."""

    groups: list[ErrorGroup]
    off_screen: dict[str, str]

    @property
    def codes(self) -> list[str]:
        """Códigos explicados na página."""
        return [c for group in self.groups for e in group.errors for c in e.codes]

    def pick(self, names: str) -> list[ErrorMessage]:
        """As mensagens de um grupo, pelo nome, ou dos códigos separados por espaço."""
        for group in self.groups:
            if group.name == names:
                return group.errors
        by_code = {c: e for group in self.groups for e in group.errors for c in e.codes}
        if unknown := set(names.split()) - by_code.keys():
            raise ValueError(f"erros.yml does not have: {sorted(unknown)}")
        return [by_code[code] for code in names.split()]


def load_errors(docs: Path) -> Errors:
    """Lê as mensagens de `docs`."""
    data = yaml.safe_load((docs / "erros.yml").read_text(encoding="utf-8"))
    groups = [
        ErrorGroup(
            name=group["nome"],
            note=group.get("nota", ""),
            errors=[
                ErrorMessage(
                    message=error["mensagem"],
                    codes=tuple(error.get("codigos", ())),
                    prefix=error.get("comeca_com", ""),
                    action=inline(error["fazer"]),
                )
                for error in group["erros"]
            ],
        )
        for group in data["grupos"]
    ]
    return Errors(groups, data["fora_da_tela"])
