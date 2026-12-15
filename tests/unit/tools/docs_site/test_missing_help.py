"""Scenarios of missing_help and gone_codes, in tools/docs_site/check.py:

- Every screen with a page and every code explained or off the screen: nothing is missing
- A screen of the menu without a page, or with one still to write, is missing
- A code without explanation, or explained twice, is a problem
- A code the app does not have is only listed
"""

import pytest

from tools.docs_site.check import gone_codes, missing_help
from tools.docs_site.content import Page, Site
from tools.docs_site.errors import ErrorGroup, ErrorMessage, Errors
from tools.docs_site.text import inline


@pytest.fixture
def app(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets/strings.py").write_text(
        'SIDEBAR_GROUP_QUERIES = "Consultas"\n'
        'SIDEBAR_NAV_PRODUCTS     = "Produtos"\n'
        'SIDEBAR_NAV_META = "Meta"\n',
        encoding="utf-8",
    )
    (tmp_path / "sheet.py").write_text(
        "raise SheetError(code=\"DS11\")\nraise SheetError(code = 'DS12')\n",
        encoding="utf-8",
    )
    return tmp_path


def _site(*titles, pending=()):
    features = [
        Page(title.lower(), title, "", title, None, title in pending)
        for title in titles
    ]
    return Site("", [], {}, [], features, "2026", "KINGS")


def _errors(*codes, off_screen=()):
    message = ErrorMessage("Algo falhou.", codes, "", inline("Tente de novo"))
    return Errors(
        [ErrorGroup("Planilha", "", [message])], dict.fromkeys(off_screen, "")
    )


class TestMissingHelp:
    def test_nothing_is_missing(self, app):
        # Given
        errors = _errors("DS11", off_screen=["DS12"])
        # When / Then
        assert missing_help(_site("Produtos", "Meta"), errors, app) == []

    @pytest.mark.parametrize(
        "site",
        [_site("Produtos"), _site("Produtos", "Meta", pending=["Meta"])],
        ids=["no page", "still to write"],
    )
    def test_a_screen_without_a_page_is_missing(self, app, site):
        # When
        missing = missing_help(site, _errors("DS11", "DS12"), app)
        # Then
        assert missing == ["Tela Meta sem página na ajuda: docs/site.yml"]

    @pytest.mark.parametrize(
        ("errors", "expected"),
        [
            (_errors("DS11"), "Código DS12 sem explicação na ajuda: docs/erros.yml"),
            (
                _errors("DS11", "DS12", off_screen=["DS11"]),
                "Código DS11 explicado mais de uma vez: docs/erros.yml",
            ),
        ],
        ids=["missing", "twice"],
    )
    def test_a_code_must_be_explained_once(self, app, errors, expected):
        # When / Then
        assert missing_help(_site("Produtos", "Meta"), errors, app) == [expected]


class TestGoneCodes:
    def test_a_code_the_app_does_not_have_is_only_listed(self, app):
        # Given
        errors = _errors("DS11", "DS12", "DS99")
        # When / Then
        assert gone_codes(errors, app) == ["DS99"]
        assert missing_help(_site("Produtos", "Meta"), errors, app) == []
