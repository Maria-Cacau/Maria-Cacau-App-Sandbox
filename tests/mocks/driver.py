"""Dublês do driver: signals de pedidos, uma janela com os componentes que o driver manuseia e um diálogo."""

from datetime import date

from mc_designsystem.components import (DSButton, DSDateInput, DSDialog,
                                        DSDialogAction, DSDialogActionRole,
                                        DSDialogModel, DSOption, DSTable,
                                        DSTableColumn, DSTabs, DSTextInput)
from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtWidgets import QDialog, QPushButton, QVBoxLayout, QWidget


class RequestSignals(QObject):
    """Os dois signals do barramento do app que o rastreador de pedidos observa."""

    started = pyqtSignal(object)
    finished = pyqtSignal(object)


class DriverWindow(QWidget):
    """Janela com um exemplo de cada componente; `events` guarda o que o usuário fez nela."""

    def __init__(self) -> None:
        super().__init__()
        self.events: list[str] = []
        self.dialog_answer: DSDialogAction | None = None
        self.button = DSButton("Consultar", identifier="screen.query")
        self.disabled = DSButton("Salvar", identifier="screen.save")
        self.disabled.setEnabled(False)
        self.name = DSTextInput("Nome", identifier="screen.name")
        self.day = DSDateInput("Dia", date(2026, 12, 13), identifier="screen.day")
        self.tabs = DSTabs(
            [DSOption("first", "Primeira"), DSOption("second", "Segunda")], identifier="screen.tabs"
        )
        self.table = DSTable([DSTableColumn("Produto"), DSTableColumn("Total")], identifier="screen.table")
        self.table.set_rows([("Bombom", "30 un"), ("Trufa", "25 un")])
        self.hidden = DSButton("Escondido", identifier="screen.hidden")
        self.hidden.hide()
        self.unnamed = QPushButton("Sem nome")
        self.confirm = DSButton("Limpar", identifier="screen.clear")

        layout = QVBoxLayout(self)
        for widget in (self.button, self.disabled, self.name, self.day, self.tabs, self.table, self.hidden,
                       self.unnamed, self.confirm):
            layout.addWidget(widget)
        self.button.clicked.connect(lambda: self.events.append("query"))
        self.name.findChild(QWidget, "screen.name.field").returnPressed.connect(lambda: self.events.append("enter"))
        self.tabs.current_changed.connect(lambda key: self.events.append(f"tab:{key}"))
        self.confirm.clicked.connect(self._ask)

    def _ask(self) -> None:
        """Abre o diálogo de confirmação com o `exec()` do Qt, que só volta quando o usuário responde; o `exec()` do
        design system é trocado pelos testes de tela, e aqui o loop aninhado de verdade é o que importa."""
        confirm = DSDialogAction("Limpar", DSDialogActionRole.DESTRUCTIVE)
        cancel = DSDialogAction("Cancelar", DSDialogActionRole.CANCEL, default=True)
        dialog = DSDialog(
            self, title="Limpar tudo", model=DSDialogModel(title="Limpar tudo", message="Tem certeza?"),
            actions=[confirm, cancel],
        )
        QDialog.exec(dialog)
        self.dialog_answer = dialog.chosen
        self.events.append("confirmed" if self.dialog_answer is confirm else "cancelled")
        dialog.deleteLater()
