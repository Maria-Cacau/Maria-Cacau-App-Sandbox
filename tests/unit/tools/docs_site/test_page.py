"""Scenarios of tools/docs_site/page.py:

- Each `##` is a section, and the marks say where it goes
- Each `###` is a step, with its number when it has one
- A picture becomes a button that opens it larger, never wider than its real size
- A note becomes a box; in a section marked `ao-lado`, it leaves the text
- In the band, the picture of a section marked `ao-lado` leaves the text too
- `erros:` becomes the table of the codes, or of a whole group
- Lists and tables get the look of the prototype
- An unknown mark, an unknown code and text before the first section are errors
"""

import pytest
from PIL import Image

from tools.docs_site.errors import ErrorGroup, ErrorMessage, Errors
from tools.docs_site.page import PageReader
from tools.docs_site.text import inline

_ERRORS = Errors(
    groups=[
        ErrorGroup(
            name="Planilha",
            note="",
            errors=[
                ErrorMessage("Link inválido.", (), "", inline("Copie o link")),
                ErrorMessage("Sem permissão.", ("DS11",), "", inline("Compartilhe")),
            ],
        )
    ],
    off_screen={},
)


@pytest.fixture
def read(tmp_path):
    images = tmp_path / "images"
    images.mkdir()
    for name, size in (("wide.png", (1240, 800)), ("narrow.png", (1020, 240))):
        Image.new("RGB", size).save(images / name)

    def build(body):
        page = tmp_path / "page.md"
        page.write_text(
            f"---\nabertura: Serve **para isso**.\n---\n\n{body}\n", "utf-8"
        )
        return PageReader(tmp_path, images, _ERRORS).read("page")

    return build


class TestSections:
    def test_in_the_band_the_note_and_the_picture_leave_the_text(self, read):
        # When
        (section,) = read(
            "## Quando fazer {faixa indice ao-lado}\n\nSempre.\n\n"
            '!!! alerta "Cuidado"\n    Antes, prepare.\n\n![Tela](wide.png)'
        ).sections
        # Then
        assert section.body == "<p>Sempre.</p>"
        assert "Antes, prepare." in section.notes
        assert 'alt="Tela"' in section.figure

    def test_each_heading_is_a_section_and_the_marks_say_where_it_goes(self, read):
        # When
        content = read(
            "## Quando usar {faixa}\n\nSempre.\n\n"
            "## Antes {faixa indice}\n\nPrepare.\n\n"
            "## Não funcionou?\n\nVeja."
        )
        # Then
        assert content.opening == "Serve <strong>para isso</strong>."
        assert [(s.title, s.in_band, s.in_index) for s in content.sections] == [
            ("Quando usar", True, False),
            ("Antes", True, True),
            ("Não funcionou?", False, True),
        ]
        assert content.sections[2].anchor == "não-funcionou"

    def test_each_step_has_its_number_when_it_has_one(self, read):
        # When
        steps = (
            read("## Como\n\n### 1. Menu > Meta\n\nAbra.\n\n### Por Dia\n\nVeja.")
            .sections[0]
            .steps
        )
        # Then
        assert [(s.number, s.title, s.body) for s in steps] == [
            ("1", "Menu > Meta", "<p>Abra.</p>"),
            ("", "Por Dia", "<p>Veja.</p>"),
        ]


class TestBlocks:
    @pytest.mark.parametrize(
        ("file", "is_limited"), [("wide.png", False), ("narrow.png", True)]
    )
    def test_a_picture_opens_larger_and_is_never_wider_than_its_size(
        self, read, file, is_limited
    ):
        # When
        body = read(f'## Tela\n\n![Botão "Salvar"]({file})').sections[0].body
        # Then
        assert f'data-zoom="img/{file}"' in body
        assert 'alt="Botão &#34;Salvar&#34;"' in body
        assert ("max-width:1020px" in body) is is_limited

    def test_a_note_becomes_a_box_in_the_text(self, read):
        # When
        section = read(
            '## Trocar\n\nAntes.\n\n!!! alerta "Cuidado"\n    Use **Salvar**.\n\nDepois.'
        ).sections[0]
        # Then
        assert 'class="aviso aviso-alerta"' in section.body
        assert "<p>Use <strong>Salvar</strong>.</p>" in section.body
        assert section.body.endswith("<p>Depois.</p>")
        assert section.notes == ""

    def test_a_note_beside_the_section_leaves_the_text(self, read):
        # When
        section = read(
            '## E agora? {ao-lado}\n\nTente.\n\n!!! info "Dica"\n    De novo.'
        ).sections[0]
        # Then
        assert section.body == "<p>Tente.</p>"
        assert "De novo." in section.notes

    @pytest.mark.parametrize(
        ("names", "messages"),
        [
            ("DS11", ["Sem permissão."]),
            ("Planilha", ["Link inválido.", "Sem permissão."]),
        ],
    )
    def test_errors_become_the_table_of_the_codes_or_the_group(
        self, read, names, messages
    ):
        # When
        body = read(f"## Não funcionou?\n\nerros: {names}").sections[0].body
        # Then
        assert body.count("<tr data-error=") == len(messages)
        assert all(message in body for message in messages)


class TestLook:
    def test_lists_get_the_look_of_the_prototype(self, read):
        # When
        body = read("## Listas\n\n- Um\n\nDepois:\n\n1. Primeiro\n").sections[0].body
        check = read("## Lista\n\n- [ ] Feito").sections[0].body
        # Then
        assert '<ul class="lista">' in body
        assert "<li><span>Primeiro</span></li>" in body
        assert check.startswith('<ul class="confere">\n<li><svg')

    def test_a_table_has_the_first_column_as_title(self, read):
        # When
        body = read("## Valores\n\n| Valor | Quem |\n|---|---|\n| Enviado | O app |")
        # Then
        assert (
            '<tr><th scope="row">Enviado</th><td data-l="Quem">O app</td></tr>'
            in body.sections[0].body
        )

    def test_a_situation_shows_its_color_and_icon(self, read):
        # When
        body = (
            read(
                "## Situação\n\n| Na tela | Quer dizer |\n|---|---|\n| (ok) Pronto | Sim |"
            )
            .sections[0]
            .body
        )
        # Then
        assert 'class="tab sit"' in body
        assert '<span class="sit-n sit-ok"><svg' in body
        assert "(ok)" not in body


class TestErrors:
    @pytest.mark.parametrize(
        ("body", "message"),
        [
            ("## Título {lado}\n\nTexto.", "unknown mark: lado"),
            ("## Título\n\nerros: DS99", "does not have: \\['DS99'\\]"),
            ("Texto solto.\n\n## Título\n\nTexto.", "before the first section"),
        ],
        ids=["mark", "code", "loose text"],
    )
    def test_what_the_page_cannot_show_is_an_error(self, read, body, message):
        # When / Then
        with pytest.raises(ValueError, match=message):
            read(body)
