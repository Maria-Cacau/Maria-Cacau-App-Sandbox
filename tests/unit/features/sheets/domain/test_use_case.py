"""`SheetsUseCase`: a sessão acompanha as planilhas.

Cenários:
- conectar: autenticado a nova vira a em uso na sessão; sem autenticar a sessão não muda;
- selecionar: a escolhida vira a em uso (id e nome);
- remover: a em uso limpa a sessão e nenhuma outra assume ao reabrir; outra planilha deixa a sessão;
- renomear: a em uso atualiza o nome na sessão; outra planilha não mexe nela;
- cada operação devolve a planilha afetada (ou nulo/lista nas consultas);
- falha do backend ao conectar, selecionar ou remover: o erro sobe e a sessão continua como estava.

Fora deste arquivo: o que é salvo e enviado ao backend (repository).
"""

import pytest

from maria_cacau.core import session
from maria_cacau.core.network import HTTPRequestError
from maria_cacau.features.sheets.domain.models import SheetModel
from maria_cacau.features.sheets.domain.use_case import SheetsUseCase
from tests.mocks.settings import (SHEET_URL, BackendSpy, install_backend,
                                  seed_sheets)


@pytest.fixture
def backend() -> BackendSpy:
    return install_backend()


def _in_use(sheet_id: str, name: str) -> None:
    session.active_sheet_id = sheet_id
    session.active_sheet_name = name


class TestSheetsUseCaseConnect:
    def test_authenticated_connect_makes_it_the_one_in_use(self, backend: BackendSpy) -> None:
        """Planilha nova com sessão autenticada passa a ser a em uso."""
        # Given
        session.is_authenticated = True
        seed_sheets([("Antiga", "s1")], active="s1")
        _in_use("s1", "Antiga")

        # When
        sheet = SheetsUseCase().connect(SHEET_URL.format("s2"), "Nova")

        # Then
        assert sheet == SheetModel("Nova", "s2")
        assert (session.active_sheet_id, session.active_sheet_name) == ("s2", "Nova")

    def test_unauthenticated_connect_keeps_the_session(self, backend: BackendSpy) -> None:
        """Sem autenticar, a sessão fica como estava."""
        # When
        sheet = SheetsUseCase().connect(SHEET_URL.format("s2"), "Nova")

        # Then
        assert sheet == SheetModel("Nova", "s2")
        assert (session.active_sheet_id, session.active_sheet_name) == (None, None)


class TestSheetsUseCaseSelect:
    def test_select_sets_id_and_name_in_the_session(self, backend: BackendSpy) -> None:
        """Escolher uma planilha a coloca em uso."""
        # Given
        seed_sheets([("Primeira", "s1"), ("Segunda", "s2")], active="s1")
        _in_use("s1", "Primeira")

        # When
        sheet = SheetsUseCase().select("s2")

        # Then
        assert sheet == SheetModel("Segunda", "s2")
        assert (session.active_sheet_id, session.active_sheet_name) == ("s2", "Segunda")


class TestSheetsUseCaseRemove:
    def test_removing_the_one_in_use_clears_the_session_and_no_other_takes_over(
        self, backend: BackendSpy,
    ) -> None:
        """Remover a em uso esvazia a sessão, e ao reabrir nenhuma das restantes assume."""
        # Given
        use_case = SheetsUseCase()
        seed_sheets([("Primeira", "s1"), ("Segunda", "s2")], active="s1")
        _in_use("s1", "Primeira")

        # When
        removed = use_case.remove("s1")

        # Then
        assert removed == SheetModel("Primeira", "s1")
        assert (session.active_sheet_id, session.active_sheet_name) == (None, None)
        assert [sheet.sheet_id for sheet in use_case.load_all()] == ["s2"]
        assert use_case.repository.active_sheet_id_from_cache() is None

    def test_removing_another_sheet_keeps_the_session(self, backend: BackendSpy) -> None:
        """Remover outra planilha não mexe na em uso."""
        # Given
        seed_sheets([("Primeira", "s1"), ("Segunda", "s2")], active="s1")
        _in_use("s1", "Primeira")

        # When
        removed = SheetsUseCase().remove("s2")

        # Then
        assert removed == SheetModel("Segunda", "s2")
        assert (session.active_sheet_id, session.active_sheet_name) == ("s1", "Primeira")


class TestSheetsUseCaseRename:
    def test_renaming_the_one_in_use_updates_the_session_name(self, backend: BackendSpy) -> None:
        """O nome novo aparece na sessão, o id continua."""
        # Given
        seed_sheets([("Primeira", "s1"), ("Segunda", "s2")], active="s1")
        _in_use("s1", "Primeira")

        # When
        renamed = SheetsUseCase().update_name("s1", "Nova")

        # Then
        assert renamed == SheetModel("Nova", "s1")
        assert (session.active_sheet_id, session.active_sheet_name) == ("s1", "Nova")

    def test_renaming_another_sheet_keeps_the_session_name(self, backend: BackendSpy) -> None:
        """Renomear outra planilha deixa a sessão intacta."""
        # Given
        seed_sheets([("Primeira", "s1"), ("Segunda", "s2")], active="s1")
        _in_use("s1", "Primeira")

        # When
        renamed = SheetsUseCase().update_name("s2", "Nova")

        # Then
        assert renamed == SheetModel("Nova", "s2")
        assert (session.active_sheet_id, session.active_sheet_name) == ("s1", "Primeira")


class TestSheetsUseCaseQueries:
    def test_load_all_and_find_by_link_return_what_is_saved(self, backend: BackendSpy) -> None:
        """Listar devolve as planilhas; buscar devolve a do link ou nulo."""
        # Given
        seed_sheets([("Primeira", "s1"), ("Segunda", "s2")])
        use_case = SheetsUseCase()

        # When / Then
        assert use_case.load_all() == [SheetModel("Primeira", "s1"), SheetModel("Segunda", "s2")]
        assert use_case.find_by_link(SHEET_URL.format("s2")) == SheetModel("Segunda", "s2")
        assert use_case.find_by_link(SHEET_URL.format("s9")) is None


class TestSheetsUseCaseBackendFailure:
    @pytest.fixture(autouse=True)
    def filled_state(self, backend: BackendSpy) -> None:
        session.is_authenticated = True
        seed_sheets([("Primeira", "s1"), ("Segunda", "s2")], active="s1")
        _in_use("s1", "Primeira")
        backend.fail(HTTPRequestError("sem rede"))

    def test_connect_error_keeps_the_session(self) -> None:
        """Conectar sem o backend: o erro sobe e a sessão continua na planilha em uso."""
        # When
        with pytest.raises(HTTPRequestError):
            SheetsUseCase().connect(SHEET_URL.format("s3"), "Terceira")

        # Then
        assert (session.active_sheet_id, session.active_sheet_name) == ("s1", "Primeira")

    def test_select_error_keeps_the_session(self) -> None:
        """Selecionar sem o backend: o erro sobe e a sessão não troca de planilha."""
        # When
        with pytest.raises(HTTPRequestError):
            SheetsUseCase().select("s2")

        # Then
        assert (session.active_sheet_id, session.active_sheet_name) == ("s1", "Primeira")

    def test_remove_error_keeps_the_session(self) -> None:
        """Remover a em uso sem o backend: o erro sobe e a sessão continua nela."""
        # When
        with pytest.raises(HTTPRequestError):
            SheetsUseCase().remove("s1")

        # Then
        assert (session.active_sheet_id, session.active_sheet_name) == ("s1", "Primeira")
