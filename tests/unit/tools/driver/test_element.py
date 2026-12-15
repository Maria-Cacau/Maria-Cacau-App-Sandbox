"""Linha de um elemento no terminal.

Cenários:
- tipo e identificador sempre; texto entre aspas, valor depois de `=`, marcas entre colchetes;
- sem identificador aparece `-`; valor vazio aparece como `""`;
- a profundidade indenta e texto longo é cortado;
- o dicionário reconstrói o elemento (é o que viaja entre o app e o cliente).
"""

from tools.driver.element import Element


class TestElement:
    def test_line_has_type_id_text_value_and_flags(self):
        # Given
        element = Element(1, "input", "a.b", "Nome", "Maria", ["desabilitado"])

        # When / Then
        assert element.line() == '  input a.b "Nome" = Maria [desabilitado]'

    def test_missing_id_and_empty_value(self):
        # When / Then
        assert Element(0, "button", None, "Salvar", None, ["sem id"]).line() == 'button - "Salvar" [sem id]'
        assert Element(0, "input", "x", None, "").line() == 'input x = ""'

    def test_long_text_is_cut_and_whitespace_collapsed(self):
        # Given
        element = Element(0, "label", None, "palavra  " * 20)

        # When
        text = element.line()

        # Then
        assert text.endswith('…"') and "  " not in text

    def test_dict_round_trip(self):
        # Given
        element = Element(2, "tab", "t.option.a", "A", None, ["selecionada"])

        # When / Then
        assert Element(**element.as_dict()) == element
