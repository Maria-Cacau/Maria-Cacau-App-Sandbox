"""Descreve o que o usuário vê: cada elemento com identificador, tipo, texto ou valor e se está desabilitado."""

import re

from mc_designsystem.components import (DSAreaInput, DSBadge, DSBarChart,
                                        DSButton, DSCheckbox, DSDateInput,
                                        DSDetailList, DSDialog, DSEmptyState,
                                        DSNotice, DSSectionHeader,
                                        DSSelectInput, DSSidebar, DSStatCard,
                                        DSStatusBar, DSTable, DSTabs,
                                        DSTextInput)
from mc_designsystem.helpers import DSIdentifierPart
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QAbstractButton, QAbstractItemView,
                             QAbstractSpinBox, QComboBox, QLabel, QLineEdit,
                             QMenuBar, QScrollBar, QWidget)

from .element import Element, short
from .locate import identifier_of, part_text, tab_identifiers

_INTERACTIVE = (QAbstractButton, QLineEdit, QComboBox, QAbstractSpinBox, QAbstractItemView)
_SKIPPED = (QMenuBar, QScrollBar)
_KINDS = {
    QAbstractButton: "button",
    QLineEdit: "input",
    QComboBox: "select",
    QAbstractSpinBox: "input",
    QAbstractItemView: "list",
}
_BUTTONS_ONLY = (DSEmptyState, DSNotice, DSSectionHeader, DSTable)
_TABLE_PARTS = (DSIdentifierPart.TITLE, DSIdentifierPart.SUBTITLE, DSIdentifierPart.TRAILING)
_TAGS = re.compile(r"<[^>]+>")
_MNEMONIC = re.compile(r"&(?=\w)")


def _plain(text: str) -> str:
    """Texto sem as marcas de rich text e sem o `&` de atalho de teclado dos diálogos do Qt."""
    return _MNEMONIC.sub("", _TAGS.sub("", text)).strip()


def _key(key: object) -> str:
    return str(getattr(key, "value", key))


def label_text(label: QLabel) -> str:
    """Texto inteiro do rótulo: o `DSLabel` mostra o que cabe na largura e guarda o resto."""
    return getattr(label, "_full_text", label.text())


def date_text(widget: DSDateInput) -> str:
    return widget.date.strftime("%d/%m/%Y")


def table_summary(table: DSTable) -> str:
    lines = table.to_text().split("\n")
    return f"{len(lines) - 1} linha(s) x {len(lines[0].split(chr(9)))} coluna(s)"


def read_value(widget: QWidget) -> str | None:
    """Valor completo que o usuário lê no widget; `None` quando o widget não tem um valor próprio."""
    match widget:
        case DSTable():
            return widget.to_text()
        case DSDateInput():
            return date_text(widget)
        case DSSelectInput() | DSTabs() | DSSidebar():
            return _key(widget.current_key)
        case DSDetailList():
            return "\n".join(f"{row.label}\t{row.value}" for row in widget.rows)
        case DSTextInput() | DSAreaInput() | DSBadge() | DSNotice() | DSStatusBar():
            return widget.text if not callable(widget.text) else widget.text()
        case QLabel():
            return label_text(widget)
        case QAbstractButton() | QLineEdit():
            return widget.text()
    return None


def _input(kind: str, widget: QWidget, identifier: str | None, value: str | None, depth: int) -> Element:
    label = part_text(widget, identifier or "", DSIdentifierPart.LABEL)
    error = part_text(widget, identifier or "", DSIdentifierPart.ERROR)
    flags = _flags(widget) + ([f"erro: {short(error)}"] if error else [])
    return Element(depth, kind, identifier, label, value, flags)


def _flags(widget: QWidget) -> list[str]:
    return [] if widget.isEnabled() else ["desabilitado"]


def _table_parts(table: DSTable, identifier: str | None) -> str | None:
    """Título, subtítulo e detalhe que as tabelas de grupo mostram acima das linhas."""
    texts = [part_text(table, identifier or "", part) for part in _TABLE_PARTS]
    return " · ".join(text for text in texts if text) or None


def _sidebar_items(sidebar: DSSidebar, identifier: str) -> str:
    """Os itens da sidebar numa linha só, como o sufixo de `<id>.item.<chave>`; desabilitado leva `!`."""
    prefix = f"{identifier}.item."
    buttons = [b for b in sidebar.findChildren(QAbstractButton) if b.objectName().startswith(prefix)]
    items = "|".join(b.objectName().removeprefix(prefix) + ("" if b.isEnabled() else "!") for b in buttons)
    return f"{prefix}{{{items}}}"


def _describe(widget: QWidget, identifier: str | None, depth: int) -> tuple[Element | None, bool]:
    """Elemento do widget (ou `None` quando não há o que mostrar) e se a descrição segue pelos filhos."""
    name = identifier or ""
    flags = _flags(widget)
    match widget:
        case DSDialog():
            title = part_text(widget, name, DSIdentifierPart.TITLE) or widget.title
            return Element(depth, "dialog", identifier, title, part_text(widget, name, DSIdentifierPart.MESSAGE), flags), True
        case DSButton():
            return Element(depth, "button", identifier, widget.text(), None, flags), False
        case DSTextInput() | DSAreaInput():
            return _input("input", widget, identifier, widget.text, depth), False
        case DSDateInput():
            return _input("date", widget, identifier, date_text(widget), depth), False
        case DSSelectInput():
            return _input("select", widget, identifier, read_value(widget), depth), False
        case DSCheckbox():
            return Element(depth, "checkbox", identifier, None, None, flags), False
        case DSTabs():
            return Element(depth, "tabs", identifier, None, _key(widget.current_key), flags), True
        case DSSidebar():
            return Element(depth, "sidebar", identifier, _sidebar_items(widget, name), _key(widget.current_key), flags), False
        case DSTable():
            return Element(depth, "table", identifier, _table_parts(widget, identifier), table_summary(widget), flags), True
        case DSStatCard():
            title = part_text(widget, name, DSIdentifierPart.TITLE)
            return Element(depth, "stat", identifier, title, part_text(widget, name, DSIdentifierPart.VALUE), flags), False
        case DSNotice():
            return Element(depth, "notice", identifier, _plain(widget.text), None, flags), True
        case DSBadge():
            return Element(depth, "badge", identifier, widget.text, None, flags), False
        case DSStatusBar():
            return Element(depth, "status", identifier, widget.text, None, flags), False
        case DSDetailList():
            rows = "; ".join(f"{row.label}: {row.value}" for row in widget.rows)
            return Element(depth, "details", identifier, None, rows, flags), False
        case DSBarChart():
            items = "; ".join(f"{item.label}: {item.value:g}" for item in widget.items)
            return Element(depth, "chart", identifier, None, items, flags), False
        case DSEmptyState():
            title = _plain(part_text(widget, name, DSIdentifierPart.TITLE) or "")
            return Element(depth, "empty", identifier, title, part_text(widget, name, DSIdentifierPart.MESSAGE), flags), True
        case DSSectionHeader():
            return Element(depth, "header", identifier, widget.title, None, flags), True
        case QLabel():
            text = _plain(label_text(widget))
            return (Element(depth, "label", identifier, text, None, flags) if any(c.isalnum() for c in text) else None), False
        case _ if isinstance(widget, _INTERACTIVE):
            text = _plain(widget.text()) if isinstance(widget, QAbstractButton) else None
            value = widget.text() if isinstance(widget, QLineEdit) else None
            kind = next(kind for base, kind in _KINDS.items() if isinstance(widget, base))
            return Element(depth, kind, identifier, text, value, flags + ([] if identifier else ["sem id"])), False
    if identifier is not None:
        return Element(depth, "group", identifier, None, None, flags), True
    return None, True


def _tab_elements(tabs: DSTabs, depth: int) -> list[Element]:
    elements = []
    for name, index in tab_identifiers(tabs):
        flags = ["selecionada"] if index == tabs.currentIndex() else []
        flags += [] if tabs.isTabEnabled(index) else ["desabilitado"]
        elements.append(Element(depth, "tab", name, tabs.tabText(index), None, flags))
    return elements


def describe(root: QWidget) -> list[Element]:
    """Elementos visíveis sob `root` (inclusive ele), em ordem de leitura; os que têm identificador e
    filhos aninham o que há dentro. Tabelas, cabeçalhos de seção e avisos só mostram os botões que
    contêm, porque o resto já está no próprio elemento."""
    elements: list[Element] = []

    def visit(widget: QWidget, depth: int, buttons_only: bool = False) -> None:
        if not widget.isVisible() or isinstance(widget, _SKIPPED):
            return
        if buttons_only and not isinstance(widget, DSButton):
            for child in widget.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly):
                visit(child, depth, True)
            return
        element, descend = _describe(widget, identifier_of(widget), depth)
        if element is not None:
            elements.append(element)
        if isinstance(widget, DSTabs):
            elements.extend(_tab_elements(widget, depth + 1))
        if descend:
            inner = depth + (element is not None)
            for child in widget.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly):
                visit(child, inner, isinstance(widget, _BUTTONS_ONLY))

    visit(root, 0)
    return elements
