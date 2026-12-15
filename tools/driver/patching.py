"""Trocas de atributo desfazíveis, com conferência de que continuam valendo."""

from typing import Any


class Patches:
    """Registra cada troca feita para poder desfazê-la e para conferir, depois, que nenhuma foi desfeita."""

    def __init__(self) -> None:
        self._applied: list[tuple[Any, str, Any, Any]] = []

    def set(self, owner: Any, name: str, value: Any) -> None:
        """Troca `owner.name`; o atributo precisa existir no próprio `owner`, não herdado."""
        original = vars(owner)[name]
        setattr(owner, name, value)
        self._applied.append((owner, name, original, value))

    def missing(self) -> list[str]:
        """Trocas que não estão mais valendo."""
        return [f"{getattr(owner, '__name__', owner)}.{name}" for owner, name, _, value in self._applied if vars(owner).get(name) is not value]

    def undo(self) -> None:
        for owner, name, original, _ in reversed(self._applied):
            setattr(owner, name, original)
        self._applied.clear()
