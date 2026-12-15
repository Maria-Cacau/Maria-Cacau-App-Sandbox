"""Scenarios of tools/docs_site/errors.py:

- The file becomes groups of messages, and the codes that never reach the screen stay apart
- The codes show as one, as many, as a prefix or not at all
- The search compares the message, the codes and what to do, without HTML
"""

import pytest

from tools.docs_site.errors import ErrorMessage, load_errors
from tools.docs_site.text import inline


def _error(codes=(), prefix="", action="Tente de novo"):
    return ErrorMessage("Algo falhou.", codes, prefix, inline(action))


class TestLoad:
    def test_the_file_becomes_groups_and_off_screen_codes(self, tmp_path):
        # Given
        (tmp_path / "erros.yml").write_text(
            "grupos:\n"
            "  - nome: Planilha\n"
            "    erros:\n"
            "      - {mensagem: Sem permissão., codigos: [DS11], fazer: Compartilhe}\n"
            "      - {mensagem: Sem resposta., comeca_com: HTTP, fazer: Espere}\n"
            "fora_da_tela: {DS99: só no log}\n",
            encoding="utf-8",
        )
        # When
        errors = load_errors(tmp_path)
        # Then
        assert [group.name for group in errors.groups] == ["Planilha"]
        assert [e.message for e in errors.groups[0].errors] == [
            "Sem permissão.",
            "Sem resposta.",
        ]
        assert errors.codes == ["DS11"]
        assert errors.off_screen == {"DS99": "só no log"}


class TestErrorMessage:
    @pytest.mark.parametrize(
        ("error", "expected"),
        [
            (_error(codes=("DS11",)), "Código DS11"),
            (_error(codes=("AUTH002", "AUTH003")), "Códigos AUTH002, AUTH003"),
            (_error(prefix="HTTP"), "Código que começa com HTTP"),
            (_error(), ""),
        ],
        ids=["one", "many", "prefix", "none"],
    )
    def test_the_codes_show_as(self, error, expected):
        # When / Then
        assert error.code == expected

    def test_the_search_compares_everything_without_html(self):
        # Given
        error = _error(codes=("DS11",), action='Veja [a "ajuda"](x.html) & **tente**')
        # When / Then
        assert error.search.split() == [
            "Algo",
            "falhou.",
            "DS11",
            "Veja",
            "a",
            '"ajuda"',
            "&",
            "tente",
        ]
