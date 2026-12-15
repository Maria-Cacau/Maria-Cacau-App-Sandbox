"""`AppInitUseCase`: o que a sessão sabe ao abrir o app.

Cenários:
- sem certificado: nada é perguntado ao backend e a sessão fica vazia;
- certificado sem planilha: pré-login sem planilha, autenticado, nenhuma em uso;
- certificado e planilha: pré-login com a planilha, autenticado, planilha em uso com o nome salvo
  (a que estava em uso, não a última da lista);
- planilha em uso removida ou id guardado fora da lista: autenticado, sem planilha;
- falha na conexão (recusa, erro do servidor, rede, qualquer exceção): nunca levanta e deixa o
  usuário na tela de login, com o que já estava salvo registrado na sessão; a falha vai ao log só com
  o tipo da exceção e, se for erro do app, o código.

Fora deste arquivo: qual planilha está em uso ao reabrir (repository de planilhas).
"""

import pytest

from maria_cacau.core import session
from maria_cacau.core.network import HTTPMethod, HTTPRequestError
from maria_cacau.core.observability import AppEvent
from maria_cacau.features.auth.domain.init_use_case import AppInitUseCase
from tests.mocks.observability import spy_log
from tests.mocks.settings import (BackendSpy, install_backend,
                                  seed_certificate, seed_sheets)


@pytest.fixture
def backend() -> BackendSpy:
    return install_backend()


class TestAppInitUseCaseOpening:
    def test_without_certificate_nothing_is_asked_to_the_backend(self, backend: BackendSpy) -> None:
        """Primeira abertura: sessão vazia e nenhuma chamada."""
        # Given
        seed_sheets([("Pedidos", "s1")], active="s1")

        # When
        AppInitUseCase().initialize()

        # Then
        assert backend.requests == []
        assert (session.has_credentials_cached, session.has_sheet_cached) == (False, False)
        assert session.is_authenticated is False
        assert session.active_sheet_id is None

    def test_certificate_without_sheet(self, backend: BackendSpy) -> None:
        """Pré-login sem planilha: autenticado e nenhuma em uso."""
        # Given
        credentials = seed_certificate()

        # When
        AppInitUseCase().initialize()

        # Then
        assert [(r.method, r.path, r.body) for r in backend.requests] == [
            (HTTPMethod.POST, "/auth", {"credentials": credentials, "sheet_id": None}),
        ]
        assert (session.has_credentials_cached, session.has_sheet_cached) == (True, False)
        assert session.is_authenticated is True
        assert (session.active_sheet_id, session.active_sheet_name) == (None, None)

    @pytest.mark.parametrize(("active", "name"), [("s1", "Pedidos"), ("s2", "Entregas")])
    def test_certificate_and_sheet_open_the_one_in_use(
        self, backend: BackendSpy, active: str, name: str,
    ) -> None:
        """A planilha em uso volta com o nome salvo, seja a primeira ou a última da lista."""
        # Given
        credentials = seed_certificate()
        seed_sheets([("Pedidos", "s1"), ("Entregas", "s2")], active=active)

        # When
        AppInitUseCase().initialize()

        # Then
        assert [r.body for r in backend.requests] == [{"credentials": credentials, "sheet_id": active}]
        assert (session.has_credentials_cached, session.has_sheet_cached) == (True, True)
        assert session.is_authenticated is True
        assert (session.active_sheet_id, session.active_sheet_name) == (active, name)

    @pytest.mark.parametrize("active", ["", "s-removida"])
    def test_sheet_in_use_removed_or_unknown_opens_without_sheet(
        self, backend: BackendSpy, active: str,
    ) -> None:
        """Nenhuma outra planilha assume o lugar da removida."""
        # Given
        seed_certificate()
        seed_sheets([("Pedidos", "s1")], active=active)

        # When
        AppInitUseCase().initialize()

        # Then
        assert session.is_authenticated is True
        assert session.has_sheet_cached is False
        assert (session.active_sheet_id, session.active_sheet_name) == (None, None)


class TestAppInitUseCaseConnectionFailure:
    @pytest.mark.parametrize("failure", [
        HTTPRequestError("sem rede"),
        RuntimeError("qualquer coisa"),
        KeyError("x"),
    ])
    def test_exception_never_escapes(self, backend: BackendSpy, failure: Exception) -> None:
        """Falha ao reconectar deixa o usuário na tela de login, sem levantar."""
        # Given
        seed_certificate()
        seed_sheets([("Pedidos", "s1")], active="s1")
        backend.fail(failure)

        # When
        AppInitUseCase().initialize()

        # Then
        assert session.is_authenticated is False
        assert (session.has_credentials_cached, session.has_sheet_cached) == (True, True)
        assert (session.active_sheet_id, session.active_sheet_name) == (None, None)

    @pytest.mark.parametrize("status", [400, 401, 500])
    def test_error_response_never_escapes(self, backend: BackendSpy, status: int) -> None:
        """Resposta de erro do backend também deixa o usuário no login."""
        # Given
        seed_certificate()
        seed_sheets([("Pedidos", "s1")], active="s1")
        backend.answer(status, {"code": "DS04", "user_message": "u", "dev_message": "d"})

        # When
        AppInitUseCase().initialize()

        # Then
        assert session.is_authenticated is False
        assert session.active_sheet_id is None

    def test_failure_is_logged_with_type_and_code_only(
        self, backend: BackendSpy, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Resposta de erro: o log leva o tipo e o código, nunca o texto técnico."""
        # Given
        log = spy_log(monkeypatch)
        seed_certificate()
        backend.answer(401, {"code": "DS04", "user_message": "u", "dev_message": "Maria 11999990000"})

        # When
        AppInitUseCase().initialize()

        # Then
        assert [event for event, _ in log.calls] == [AppEvent.ERROR]
        extra = log.calls[0][1]
        assert (extra["where"], extra["code"]) == ("AppInitUseCase.pre_login", "DS04")
        assert "Maria" not in repr(log.calls)

    def test_failure_without_code_is_logged_with_the_type(
        self, backend: BackendSpy, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Exceção comum: só o tipo; o código fica vazio."""
        # Given
        log = spy_log(monkeypatch)
        seed_certificate()
        backend.fail(RuntimeError("segredo"))

        # When
        AppInitUseCase().initialize()

        # Then
        extra = log.calls[0][1]
        assert (extra["error"], extra["code"]) == ("RuntimeError", None)
        assert "segredo" not in repr(log.calls)
