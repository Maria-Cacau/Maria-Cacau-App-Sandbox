"""Localização de elementos pelo identificador.

Cenários:
- achar um elemento visível devolve o widget; uma aba de `DSTabs` devolve o `DSTabs` e a posição da aba;
- identificador inexistente sugere os parecidos, e sem parecido indica o `tree`;
- elemento escondido é recusado como invisível, e desabilitado como desabilitado;
- dois elementos visíveis com o mesmo identificador são recusados;
- nomes internos do Qt (`qt_...`) não contam como identificador, mas os dos diálogos do Qt (`fileNameEdit`) contam;
- o diálogo modal sem identificador ganha `dialog` e vira o escopo; sem diálogo o escopo é a janela.
"""

import pytest
from mc_designsystem.components import DSButton, DSTabs
from PyQt6.QtWidgets import QWidget

from tests.mocks.driver import DriverWindow
from tools.driver import locate
from tools.driver.protocol import DriverError


@pytest.fixture
def window(qtbot) -> DriverWindow:
    window = DriverWindow()
    qtbot.addWidget(window)
    window.show()
    return window


class TestLocate:
    def test_finds_visible_widget(self, window: DriverWindow):
        # When
        target = locate.find(window, "screen.query")

        # Then
        assert target.widget is window.button and target.tab is None

    def test_finds_a_tab_by_its_option_identifier(self, window: DriverWindow):
        # When
        target = locate.find(window, "screen.tabs.option.second")

        # Then
        assert isinstance(target.widget, DSTabs) and target.tab == 1

    def test_unknown_identifier_suggests_similar_ones(self, window: DriverWindow):
        # When / Then
        with pytest.raises(DriverError, match=r"Parecidos: screen\.query"):
            locate.find(window, "screen.quary")

    def test_unknown_identifier_without_similar_points_to_tree(self, window: DriverWindow):
        # When / Then
        with pytest.raises(DriverError, match="tools.driver tree"):
            locate.find(window, "zzzz")

    def test_hidden_element_is_refused_as_invisible(self, window: DriverWindow):
        # When / Then
        with pytest.raises(DriverError, match="não está visível"):
            locate.find(window, "screen.hidden")

    def test_disabled_element_is_refused(self, window: DriverWindow):
        # Given
        target = locate.find(window, "screen.save")

        # When / Then
        with pytest.raises(DriverError, match="desabilitado"):
            locate.require_enabled(target, "screen.save")

    def test_repeated_identifier_is_ambiguous(self, window: DriverWindow):
        # Given
        twin = DSButton("Outro", identifier="screen.twin")
        twin.setParent(window)
        twin.show()
        other = DSButton("Outro", identifier="screen.twin")
        other.setParent(window)
        other.show()

        # When / Then
        with pytest.raises(DriverError, match="aparece 2 vezes"):
            locate.find(window, "screen.twin")

    def test_qt_internal_names_are_not_identifiers_but_dialog_names_are(self, window: DriverWindow):
        # Given
        inner = QWidget(window)
        inner.setObjectName("qt_scrollarea_viewport")
        file_name = QWidget(window)
        file_name.setObjectName("fileNameEdit")

        # When / Then
        assert locate.identifier_of(inner) is None
        assert locate.identifier_of(file_name) == "fileNameEdit"
        assert locate.identifier_of(window.button) == "screen.query"
