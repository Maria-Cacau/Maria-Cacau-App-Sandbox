"""Descrição do que está visível: identificador, tipo, texto ou valor, e as marcas.

Cenários:
- botão, campo de texto, data, abas, tabela e elementos comuns saem com tipo, identificador e valor;
- botão desabilitado leva a marca `desabilitado`; widget escondido não aparece;
- elemento interativo sem identificador leva a marca `sem id`;
- as abas aparecem como elementos clicáveis, com a atual marcada;
- as células de uma tabela não aparecem, só o resumo; `read_value` devolve o valor completo;
- a sidebar vira uma linha com o item atual e os ids dos itens; desabilitado leva `!`;
- um diálogo mostra o título, a mensagem e os botões com os identificadores `dialog.*`;
- a data é lida em dd/mm/aaaa; o rótulo mostra o texto inteiro, sem rich text, mesmo elidido na tela.
"""

import pytest
from mc_designsystem.components import (DSDialog, DSDialogAction,
                                        DSDialogActionRole, DSDialogModel,
                                        DSLabel, DSNavGroup, DSNavItem,
                                        DSSidebar, DSTextInput)
from PyQt6.QtWidgets import QWidget

from tests.mocks.driver import DriverWindow
from tools.driver import locate
from tools.driver.describe import describe, read_value


@pytest.fixture
def window(qtbot) -> DriverWindow:
    window = DriverWindow()
    qtbot.addWidget(window)
    window.show()
    return window


def _lines(root: QWidget) -> list[str]:
    return [element.line() for element in describe(root)]


class TestDescribe:
    def test_components_show_type_identifier_and_value(self, window: DriverWindow):
        # Given
        window.name.set_text("Maria")

        # When
        lines = _lines(window)

        # Then
        assert 'button screen.query "Consultar"' in lines
        assert 'input screen.name "Nome" = Maria' in lines
        assert 'date screen.day "Dia" = 13/12/2026' in lines
        assert "table screen.table = 2 linha(s) x 2 coluna(s)" in lines

    def test_disabled_is_marked_and_hidden_is_absent(self, window: DriverWindow):
        # When
        lines = _lines(window)

        # Then
        assert 'button screen.save "Salvar" [desabilitado]' in lines
        assert not any("screen.hidden" in line for line in lines)

    def test_interactive_without_identifier_is_flagged(self, window: DriverWindow):
        # When
        lines = _lines(window)

        # Then
        assert 'button - "Sem nome" [sem id]' in lines

    def test_tabs_list_their_options_with_the_current_marked(self, window: DriverWindow):
        # When
        lines = _lines(window)

        # Then
        assert "tabs screen.tabs = first" in lines
        assert '  tab screen.tabs.option.first "Primeira" [selecionada]' in lines
        assert '  tab screen.tabs.option.second "Segunda"' in lines

    def test_read_value_returns_the_whole_table(self, window: DriverWindow):
        # When / Then
        assert read_value(window.table) == "Produto\tTotal\nBombom\t30 un\nTrufa\t25 un"
        assert read_value(window.day) == "13/12/2026"

    def test_input_error_appears_as_a_flag(self, window: DriverWindow):
        # Given
        from mc_designsystem.tokens import DSStatusType
        window.name.set_status(DSStatusType.ERROR, "Obrigatório")

        # When
        lines = _lines(window)

        # Then
        assert 'input screen.name "Nome" = "" [erro: Obrigatório]' in lines

    def test_rich_text_is_stripped_from_labels(self, qtbot):
        # Given
        parent = QWidget()
        qtbot.addWidget(parent)
        label = DSLabel("Clique em <b>Consultar</b> para ver o resumo completo", parent=parent)
        label.setFixedWidth(40)
        parent.show()

        # When
        lines = _lines(parent)

        # Then
        assert 'label - "Clique em Consultar para ver o resumo completo"' in lines

    def test_dialog_shows_title_message_and_buttons(self, qtbot):
        # Given
        dialog = DSDialog(
            title="Limpar tudo",
            model=DSDialogModel(title="Limpar tudo", message="Tem certeza?"),
            actions=[
                DSDialogAction("Limpar", DSDialogActionRole.DESTRUCTIVE),
                DSDialogAction("Cancelar", DSDialogActionRole.CANCEL, default=True),
            ],
        )
        qtbot.addWidget(dialog)
        locate.name_dialog(dialog)
        dialog.show()

        # When
        lines = _lines(dialog)

        # Then
        assert lines[0] == 'dialog dialog "Limpar tudo" = Tem certeza?'
        assert '  button dialog.action.destructive "Limpar"' in lines
        assert '  button dialog.action.cancel "Cancelar"' in lines

    def test_named_dialog_keeps_its_identifier(self, qtbot):
        # Given
        dialog = DSDialog(title="Aviso", identifier="warning")
        qtbot.addWidget(dialog)

        # When
        locate.name_dialog(dialog)

        # Then
        assert dialog.identifier == "warning"

    def test_sidebar_is_one_line_with_the_current_item(self, qtbot):
        # Given
        sidebar = DSSidebar(
            groups=[DSNavGroup("Consultas", [DSNavItem("a", "Alfa"), DSNavItem("b", "Beta", enabled=False)])],
            identifier="nav",
        )
        qtbot.addWidget(sidebar)
        sidebar.set_current("a")
        sidebar.show()

        # When
        lines = _lines(sidebar)

        # Then
        assert lines == ["sidebar nav \"nav.item.{a|b!}\" = a"]

    def test_text_input_value_is_read_as_typed(self, qtbot):
        # Given
        field = DSTextInput("Nome", identifier="n")
        qtbot.addWidget(field)
        field.set_text("x")

        # When / Then
        assert read_value(field) == "x"
