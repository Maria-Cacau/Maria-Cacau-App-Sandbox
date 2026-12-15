"""Elemento visível descrito para o terminal: o tipo de dado que `tree` troca entre o app e o cliente."""

from dataclasses import asdict, dataclass, field

_MAX_TEXT = 60


def short(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= _MAX_TEXT else text[: _MAX_TEXT - 1] + "…"


@dataclass
class Element:
    depth: int
    kind: str
    id: str | None = None
    text: str | None = None
    value: str | None = None
    flags: list[str] = field(default_factory=list)

    def line(self) -> str:
        parts = [self.kind, self.id or "-"]
        if self.text:
            parts.append(f'"{short(self.text)}"')
        if self.value is not None:
            parts.append(f"= {short(self.value)}" if self.value else '= ""')
        parts += [f"[{flag}]" for flag in self.flags]
        return "  " * self.depth + " ".join(parts)

    def as_dict(self) -> dict:
        return asdict(self)


