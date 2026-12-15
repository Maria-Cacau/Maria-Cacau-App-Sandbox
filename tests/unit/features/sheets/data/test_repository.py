"""`SheetsRepository`: planilhas salvas e qual está em uso.

Cenários:
- link: o id sai de `/spreadsheets/d/<id>` (com `_` e `-`, parando em `/`, `?` ou `#`, ou no fim do
  link); link sem isso é inválido;
- conectar: nova entra no fim, repetida só troca o nome e mantém a posição, link inválido levanta
  ValueError; sem sessão autenticada não chama o backend, mas guarda como em uso (vale ao selecionar
  o certificado de novo); autenticado seleciona no backend e guarda como em uso;
- falha do backend ao conectar, selecionar ou remover: o erro sobe e a planilha em uso guardada continua;
  ao conectar a planilha nova já ficou na lista, e ao remover a retirada da lista já foi feita
  (aceito: a lista é gravada antes da chamada);
- selecionar: backend e guarda como em uso; nome vem da lista, ou o próprio id se não estiver nela;
- buscar por link: encontrada, desconhecida e link inválido (nulo);
- remover: sai da lista; a em uso avisa o backend e guarda vazio, outra não toca em nada;
- renomear: só a planilha do id muda; id desconhecido não altera a lista;
- em uso ao reabrir: guardada na lista, guardada vazia (removida), guardada fora da lista, nada
  guardado (última da lista, ou nenhuma se não há planilhas).

Fora deste arquivo: a sessão (use case).
"""

import pytest

from maria_cacau.core import session
from maria_cacau.core.environment import DATA_DIR
from maria_cacau.core.network import HTTPMethod, HTTPRequestError
from maria_cacau.core.storage import CacheStorage, StorageKey
from maria_cacau.features.sheets.data.repository import SheetsRepository
from maria_cacau.features.sheets.domain.models import SheetModel
from tests.mocks.settings import (SHEET_URL, BackendSpy, install_backend,
                                  seed_sheets)

_cache = CacheStorage(DATA_DIR)


@pytest.fixture
def backend() -> BackendSpy:
    return install_backend()


def _saved() -> list[dict]:
    return _cache.retrieve(StorageKey.SHEETS)


class TestSheetsRepositoryLink:
    @pytest.mark.parametrize("link", [
        "https://docs.google.com/spreadsheets/d/abc123/edit#gid=0",
        "https://docs.google.com/spreadsheets/d/AbC_-9/",
        "docs.google.com/spreadsheets/d/x",
        "https://docs.google.com/spreadsheets/d/abc123?usp=sharing",
        "https://docs.google.com/spreadsheets/d/abc123#gid=0",
        "https://docs.google.com/spreadsheets/d/abc123",
    ])
    def test_valid_link(self, link: str) -> None:
        """Basta ter `/spreadsheets/d/` seguido de um id."""
        # When / Then
        assert SheetsRepository().is_valid_link(link) is True

    @pytest.mark.parametrize("link", [
        "", "texto", "https://docs.google.com/document/d/abc123/edit",
        "https://docs.google.com/spreadsheets/d/", "https://docs.google.com/spreadsheets/d//edit",
        "https://docs.google.com/spreadsheets/abc123",
    ])
    def test_invalid_link(self, link: str) -> None:
        """Sem `/spreadsheets/d/<id>` o link não vale."""
        # When / Then
        assert SheetsRepository().is_valid_link(link) is False

    @pytest.mark.parametrize(("link", "sheet_id"), [
        ("https://docs.google.com/spreadsheets/d/abc123/edit", "abc123"),
        ("https://docs.google.com/spreadsheets/d/A_b-C9/edit#gid=0", "A_b-C9"),
        ("https://docs.google.com/spreadsheets/d/1AbC23xYz/edit?usp=sharing", "1AbC23xYz"),
        ("https://docs.google.com/spreadsheets/d/id-9_Z?usp=sharing", "id-9_Z"),
        ("https://docs.google.com/spreadsheets/d/id-9_Z#gid=0", "id-9_Z"),
        ("https://docs.google.com/spreadsheets/d/id-9_Z", "id-9_Z"),
    ])
    def test_id_is_extracted_up_to_the_end_of_the_id(self, link: str, sheet_id: str) -> None:
        """O id para na barra, no `?`, no `#` ou no fim do link, e aceita `_` e `-`."""
        # When
        found = SheetsRepository().connect(link, "Nome")

        # Then
        assert found.sheet_id == sheet_id
        assert SheetsRepository().find_by_link(link) == SheetModel("Nome", sheet_id)


class TestSheetsRepositoryConnect:
    def test_new_sheet_goes_to_the_end_without_backend_when_not_authenticated(
        self, backend: BackendSpy,
    ) -> None:
        """Sem sessão autenticada não chama o backend; a nova planilha já fica guardada como em uso."""
        # Given
        seed_sheets([("Antiga", "s1")], active="s1")

        # When
        sheet = SheetsRepository().connect(SHEET_URL.format("s2"), "Nova")

        # Then
        assert sheet == SheetModel(name="Nova", sheet_id="s2")
        assert _saved() == [{"nome": "Antiga", "sheet_id": "s1"}, {"nome": "Nova", "sheet_id": "s2"}]
        assert _cache.retrieve(StorageKey.ACTIVE_SHEET) == "s2"
        assert backend.requests == []

    def test_connecting_after_removing_the_one_in_use_without_certificate_keeps_it_for_reopening(
        self, backend: BackendSpy,
    ) -> None:
        """Planilha removida, certificado limpo e outra conectada: ao reabrir a nova é a em uso."""
        # Given
        seed_sheets([("Primeira", "s1")], active="s1")
        session.is_authenticated = True
        session.active_sheet_id = "s1"
        SheetsRepository().remove("s1")
        session.is_authenticated = False
        backend.requests.clear()

        # When
        SheetsRepository().connect(SHEET_URL.format("s2"), "Nova")

        # Then
        assert SheetsRepository().active_sheet_id_from_cache() == "s2"
        assert backend.requests == []

    def test_authenticated_selects_it_in_the_backend_and_keeps_it_as_in_use(
        self, backend: BackendSpy,
    ) -> None:
        """Com sessão autenticada a nova planilha passa a ser a em uso."""
        # Given
        session.is_authenticated = True
        seed_sheets([("Antiga", "s1")], active="s1")

        # When
        SheetsRepository().connect(SHEET_URL.format("s2"), "Nova")

        # Then
        assert backend.calls() == [(HTTPMethod.PUT, "/sheet/s2")]
        assert _cache.retrieve(StorageKey.ACTIVE_SHEET) == "s2"

    def test_existing_sheet_only_changes_its_name(self, backend: BackendSpy) -> None:
        """Link já salvo não duplica nem muda de lugar."""
        # Given
        seed_sheets([("Primeira", "s1"), ("Segunda", "s2")])

        # When
        sheet = SheetsRepository().connect(SHEET_URL.format("s1"), "Renomeada")

        # Then
        assert sheet == SheetModel(name="Renomeada", sheet_id="s1")
        assert _saved() == [{"nome": "Renomeada", "sheet_id": "s1"}, {"nome": "Segunda", "sheet_id": "s2"}]

    def test_invalid_link_raises_and_saves_nothing(self, backend: BackendSpy) -> None:
        """Link sem id não chega a gravar."""
        # When
        with pytest.raises(ValueError):
            SheetsRepository().connect("https://exemplo.com", "Nome")

        # Then
        assert _saved() is None
        assert backend.requests == []


class TestSheetsRepositoryBackendFailure:
    @pytest.fixture(autouse=True)
    def filled_state(self, backend: BackendSpy) -> None:
        session.is_authenticated = True
        session.active_sheet_id = "s1"
        session.active_sheet_name = "Primeira"
        seed_sheets([("Primeira", "s1"), ("Segunda", "s2")], active="s1")
        backend.fail(HTTPRequestError("sem rede"))

    def test_connect_error_escapes_and_the_one_in_use_stays(self) -> None:
        """A nova planilha já ficou na lista (aceito), mas a em uso guardada não muda."""
        # When
        with pytest.raises(HTTPRequestError):
            SheetsRepository().connect(SHEET_URL.format("s3"), "Terceira")

        # Then
        assert _cache.retrieve(StorageKey.ACTIVE_SHEET) == "s1"
        assert [s["sheet_id"] for s in _saved()] == ["s1", "s2", "s3"]

    def test_select_error_escapes_and_the_one_in_use_stays(self) -> None:
        """Seleção que falha deixa a planilha em uso guardada e a lista como estavam."""
        # When
        with pytest.raises(HTTPRequestError):
            SheetsRepository().select("s2")

        # Then
        assert _cache.retrieve(StorageKey.ACTIVE_SHEET) == "s1"
        assert _saved() == [{"nome": "Primeira", "sheet_id": "s1"}, {"nome": "Segunda", "sheet_id": "s2"}]

    def test_remove_error_escapes_and_the_one_in_use_stays(self) -> None:
        """Remoção que falha no backend não zera a planilha em uso guardada."""
        # When
        with pytest.raises(HTTPRequestError):
            SheetsRepository().remove("s1")

        # Then
        assert _cache.retrieve(StorageKey.ACTIVE_SHEET) == "s1"


class TestSheetsRepositorySelect:
    @pytest.mark.parametrize(("sheet_id", "name"), [("s1", "Primeira"), ("s2", "Segunda")])
    def test_select_selects_in_the_backend_and_keeps_it_as_in_use(
        self, backend: BackendSpy, sheet_id: str, name: str,
    ) -> None:
        """Seleciona no backend, guarda como em uso e devolve o nome salvo."""
        # Given
        seed_sheets([("Primeira", "s1"), ("Segunda", "s2")], active="s2" if sheet_id == "s1" else "s1")

        # When
        sheet = SheetsRepository().select(sheet_id)

        # Then
        assert sheet == SheetModel(name=name, sheet_id=sheet_id)
        assert backend.calls() == [(HTTPMethod.PUT, f"/sheet/{sheet_id}")]
        assert _cache.retrieve(StorageKey.ACTIVE_SHEET) == sheet_id

    def test_unknown_sheet_is_named_by_its_id(self, backend: BackendSpy) -> None:
        """Fora da lista, o nome é o próprio id."""
        # Given
        seed_sheets([("Primeira", "s1")])

        # When
        sheet = SheetsRepository().select("zzz")

        # Then
        assert sheet == SheetModel(name="zzz", sheet_id="zzz")


class TestSheetsRepositoryFind:
    def test_finds_by_link(self) -> None:
        """Link salvo devolve a planilha com o nome guardado."""
        # Given
        seed_sheets([("Primeira", "s1"), ("Segunda", "s2")])

        # When / Then
        assert SheetsRepository().find_by_link(SHEET_URL.format("s2")) == SheetModel("Segunda", "s2")

    @pytest.mark.parametrize("link", [SHEET_URL.format("outra"), "https://exemplo.com", ""])
    def test_unknown_or_invalid_link_finds_nothing(self, link: str) -> None:
        """Link desconhecido e link inválido devolvem nulo."""
        # Given
        seed_sheets([("Primeira", "s1")])

        # When / Then
        assert SheetsRepository().find_by_link(link) is None

    def test_load_all_keeps_the_saved_order(self) -> None:
        """A lista sai na ordem em que foi salva; vazia sem nada salvo."""
        # Given
        assert SheetsRepository().load_all() == []
        seed_sheets([("B", "s2"), ("A", "s1")])

        # When / Then
        assert SheetsRepository().load_all() == [SheetModel("B", "s2"), SheetModel("A", "s1")]


class TestSheetsRepositoryRemove:
    def test_removing_the_one_in_use_tells_the_backend_and_stores_empty(
        self, backend: BackendSpy,
    ) -> None:
        """A planilha em uso sai, o backend é avisado e o valor guardado fica vazio."""
        # Given
        seed_sheets([("Primeira", "s1"), ("Segunda", "s2")], active="s1")
        session.active_sheet_id = "s1"

        # When
        sheet = SheetsRepository().remove("s1")

        # Then
        assert sheet == SheetModel("Primeira", "s1")
        assert _saved() == [{"nome": "Segunda", "sheet_id": "s2"}]
        assert backend.calls() == [(HTTPMethod.DELETE, "/sheet")]
        assert _cache.retrieve(StorageKey.ACTIVE_SHEET) == ""

    def test_removing_another_sheet_touches_nothing_else(self, backend: BackendSpy) -> None:
        """Remover uma que não está em uso não chama o backend nem muda a em uso."""
        # Given
        seed_sheets([("Primeira", "s1"), ("Segunda", "s2")], active="s1")
        session.active_sheet_id = "s1"

        # When
        SheetsRepository().remove("s2")

        # Then
        assert _saved() == [{"nome": "Primeira", "sheet_id": "s1"}]
        assert backend.requests == []
        assert _cache.retrieve(StorageKey.ACTIVE_SHEET) == "s1"

    def test_removing_an_unknown_sheet_returns_its_id_as_name(self, backend: BackendSpy) -> None:
        """Id fora da lista: nada muda e o nome devolvido é o id."""
        # Given
        seed_sheets([("Primeira", "s1")])

        # When
        sheet = SheetsRepository().remove("zzz")

        # Then
        assert sheet == SheetModel("zzz", "zzz")
        assert _saved() == [{"nome": "Primeira", "sheet_id": "s1"}]


class TestSheetsRepositoryUpdateName:
    @pytest.mark.parametrize(("sheet_id", "expected"), [
        ("s1", [{"nome": "Novo", "sheet_id": "s1"}, {"nome": "Segunda", "sheet_id": "s2"}]),
        ("s2", [{"nome": "Primeira", "sheet_id": "s1"}, {"nome": "Novo", "sheet_id": "s2"}]),
    ])
    def test_renames_only_that_sheet(self, sheet_id: str, expected: list[dict]) -> None:
        """Só a planilha do id muda de nome."""
        # Given
        seed_sheets([("Primeira", "s1"), ("Segunda", "s2")])

        # When
        sheet = SheetsRepository().update_name(sheet_id, "Novo")

        # Then
        assert sheet == SheetModel("Novo", sheet_id)
        assert _saved() == expected

    def test_unknown_id_changes_nothing(self) -> None:
        """Id fora da lista não altera nenhuma planilha."""
        # Given
        seed_sheets([("Primeira", "s1")])

        # When
        SheetsRepository().update_name("zzz", "Novo")

        # Then
        assert _saved() == [{"nome": "Primeira", "sheet_id": "s1"}]


class TestSheetsRepositoryActiveAtOpening:
    @pytest.mark.parametrize("stored", ["s1", "s2", "s3"])
    def test_stored_in_the_list_is_the_one_in_use(self, stored: str) -> None:
        """O valor guardado vale, esteja onde estiver na lista."""
        # Given
        seed_sheets([("A", "s1"), ("B", "s2"), ("C", "s3")], active=stored)

        # When / Then
        assert SheetsRepository().active_sheet_id_from_cache() == stored

    def test_stored_empty_means_removed_and_no_other_takes_over(self) -> None:
        """Vazio guardado: a em uso foi removida e sobra planilha, mas nenhuma assume."""
        # Given
        seed_sheets([("A", "s1"), ("B", "s2")], active="")

        # When / Then
        assert SheetsRepository().active_sheet_id_from_cache() is None

    def test_stored_id_outside_the_list_is_none(self) -> None:
        """Id guardado que saiu da lista não vale."""
        # Given
        seed_sheets([("A", "s1"), ("B", "s2")], active="s9")

        # When / Then
        assert SheetsRepository().active_sheet_id_from_cache() is None

    def test_nothing_stored_uses_the_last_of_the_list(self) -> None:
        """Versão anterior do app, sem valor guardado: a última da lista."""
        # Given
        seed_sheets([("A", "s1"), ("B", "s2"), ("C", "s3")])

        # When / Then
        assert SheetsRepository().active_sheet_id_from_cache() == "s3"

    def test_nothing_stored_and_no_sheets_is_none(self) -> None:
        """Sem planilhas e sem valor guardado, nenhuma em uso."""
        # When / Then
        assert SheetsRepository().active_sheet_id_from_cache() is None
