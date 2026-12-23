"""Localiza widgets pelo identificador, no escopo que o usuário alcança: o diálogo modal, se há, ou a janela."""

import difflib
import re
from collections.abc import Callable
from dataclasses import dataclass

from mc_designsystem.components import DSDialog, DSTabs
from mc_designsystem.helpers import DSIdentifierPart, ds_part_name
from PyQt6.QtWidgets import QApplication, QLabel, QWidget

from .protocol import DriverError

DIALOG_ALIAS = "dialog"
_FORMAT = re.compile(r"[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)*")
_SUGGESTIONS = 5
_HINT = "Veja os identificadores com: python -m tools.driver tree"
_OTHER_SCREEN = " Uma tela só existe depois de aberta pela sidebar."


@dataclass(frozen=True)
class Target:
    """Elemento localizado; `tab` é a posição quando o identificador é de uma aba de `DSTabs`, que
    não é um widget."""

    widget: QWidget
    tab: int | None = None


def modal_dialog() -> QWidget | None:
    return QApplication.activeModalWidget()


def name_dialog(dialog: QWidget) -> None:
    """Dá ao diálogo o identificador `dialog` quando o app não deu um: os atalhos `message` e `confirm`
    do design system não recebem identificador, e sem ele nem o título nem os botões teriam nome."""
    if isinstance(dialog, DSDialog) and dialog.identifier is None:
        dialog.set_identifier(DIALOG_ALIAS)


def dialog_title(dialog: QWidget) -> str:
    return dialog.title if isinstance(dialog, DSDialog) else dialog.windowTitle()


def scope(window: QWidget) -> QWidget:
    dialog = modal_dialog()
    if dialog is None:
        return window
    name_dialog(dialog)
    return dialog


def identifier_of(widget: QWidget) -> str | None:
    """Nome do widget quando serve de identificador: os do app são `a.b_c`; os dos diálogos do Qt (como o
    seletor de arquivo) têm nomes próprios, como `fileNameEdit`, e também entram."""
    name = widget.objectName()
    return name if _FORMAT.fullmatch(name) and not name.startswith("qt_") else None


def tab_identifiers(tabs: DSTabs) -> list[tuple[str, int]]:
    return [
        (str(tabs.tabData(index)), index)
        for index in range(tabs.count())
        if isinstance(tabs.tabData(index), str)
    ]


def part_text(widget: QWidget, identifier: str, part: DSIdentifierPart) -> str | None:
    """Texto da parte nomeada de um componente, quando ela existe e está visível."""
    label = widget.findChild(QLabel, ds_part_name(identifier, part))
    return label.text() if label is not None and label.isVisibleTo(widget) else None


def _identifiers(root: QWidget) -> dict[str, list[Target]]:
    found: dict[str, list[Target]] = {}
    for widget in [root, *root.findChildren(QWidget)]:
        name = identifier_of(widget)
        if name is not None:
            found.setdefault(name, []).append(Target(widget))
        if isinstance(widget, DSTabs):
            for tab_name, index in tab_identifiers(widget):
                found.setdefault(tab_name, []).append(Target(widget, index))
    return found


def _visible(target: Target) -> bool:
    return target.widget.isVisible()


def find(root: QWidget, identifier: str, known: Callable[[], list[str]] | None = None) -> Target:
    """O único elemento visível com o identificador. Inexistente, escondido ou repetido levanta
    `DriverError` com o que fazer; no inexistente, sugere os identificadores parecidos entre os de
    `known` (padrão: todos os visíveis, inclusive as partes internas dos componentes)."""
    if identifier == DIALOG_ALIAS and modal_dialog() is root:
        return Target(root)
    found = _identifiers(root)
    matches = found.get(identifier, [])
    if not matches:
        visible = known() if known else [name for name, targets in found.items() if any(map(_visible, targets))]
        close = difflib.get_close_matches(identifier, visible, n=_SUGGESTIONS, cutoff=0.5)
        hint = (f"Parecidos: {', '.join(close)}." if close else _HINT) + _OTHER_SCREEN
        where = " no diálogo aberto" if root is modal_dialog() else ""
        raise DriverError(f"Não existe o identificador {identifier!r}{where}. {hint}")
    shown = [target for target in matches if _visible(target)]
    if not shown:
        raise DriverError(
            f"O elemento {identifier!r} existe mas não está visível. "
            "Abra a tela ou a aba dele antes (veja: python -m tools.driver tree)."
        )
    if len(shown) > 1:
        raise DriverError(f"O identificador {identifier!r} aparece {len(shown)} vezes na tela; não dá para escolher um.")
    return shown[0]


def require_enabled(target: Target, identifier: str) -> None:
    widget = target.widget
    enabled = widget.isTabEnabled(target.tab) if target.tab is not None else widget.isEnabled()
    if not enabled:
        raise DriverError(f"O elemento {identifier!r} está desabilitado. Espere ele habilitar (wait) ou veja o motivo no tree.")
