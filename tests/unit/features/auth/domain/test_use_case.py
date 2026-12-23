"""`AuthUseCase`: a sessão acompanha o certificado.

Cenários:
- configurar com sucesso autentica a sessão; configurar com falha deixa a sessão como estava, inclusive
  com certificado já salvo e sessão autenticada (certificado e sessão intactos);
- configurar devolve a planilha em uso guardada: o certificado é enviado com o id dela e a sessão
  passa a tê-la; sem planilha guardada, ou removida, a sessão segue sem planilha em uso;
- limpar com certificado desautentica a sessão; limpar sem certificado não mexe nela;
- certificado trocado ou limpo com a Meta já enviada: a credencial antiga sai do backend; troca que falha, ou Meta
  nunca enviada, não chama `DELETE /meta`.

Fora deste arquivo: o que é lido, enviado e guardado (repository).
"""

from pathlib import Path

import pytest

from maria_cacau.core import session
from maria_cacau.core.network import HTTPMethod
from maria_cacau.features.auth.domain.errors import InvalidCertificateFileError
from maria_cacau.features.auth.domain.use_case import AuthUseCase
from tests.mocks.settings import (
    BackendSpy,
    install_backend,
    seed_sheets,
    service_account,
    write_bytes,
    write_json,
)


@pytest.fixture
def backend() -> BackendSpy:
    return install_backend()


class TestAuthUseCaseConfigure:
    def test_configure_authenticates_the_session(self, tmp_path: Path, backend: BackendSpy) -> None:
        """Certificado aceito: a sessão passa a autenticada."""
        # Given
        path = write_json(tmp_path, "c.json", service_account())

        # When
        AuthUseCase().configure(path)

        # Then
        assert session.is_authenticated is True

    def test_failed_configure_leaves_the_session_unauthenticated(
        self, tmp_path: Path, backend: BackendSpy,
    ) -> None:
        """Arquivo recusado não autentica."""
        # Given
        path = write_bytes(tmp_path, "c.json", b"nope")

        # When
        with pytest.raises(InvalidCertificateFileError):
            AuthUseCase().configure(path)

        # Then
        assert session.is_authenticated is False


class TestAuthUseCaseConfigureRestoresSheet:
    def test_stored_sheet_is_sent_and_becomes_the_one_in_use(
        self, tmp_path: Path, backend: BackendSpy,
    ) -> None:
        """Planilha guardada como em uso vale de novo ao selecionar o certificado."""
        # Given
        seed_sheets([("Primeira", "s1"), ("Segunda", "s2")], active="s2")
        path = write_json(tmp_path, "c.json", service_account())

        # When
        AuthUseCase().configure(path)

        # Then
        assert backend.requests[0].body["sheet_id"] == "s2"
        assert session.active_sheet_id == "s2"
        assert session.active_sheet_name == "Segunda"

    @pytest.mark.parametrize("stored", ["", None])
    def test_removed_or_missing_sheet_leaves_no_sheet_in_use(
        self, tmp_path: Path, backend: BackendSpy, stored: str | None,
    ) -> None:
        """Planilha em uso removida (ou lista vazia): nenhuma assume sozinha."""
        # Given
        seed_sheets([("Primeira", "s1")] if stored == "" else [], active=stored)
        path = write_json(tmp_path, "c.json", service_account())

        # When
        AuthUseCase().configure(path)

        # Then
        assert backend.requests[0].body["sheet_id"] is None
        assert session.active_sheet_id is None
        assert session.active_sheet_name is None


class TestAuthUseCaseConfigureOverExisting:
    @pytest.mark.parametrize("failure", ["bad-file", "rejected"])
    def test_failure_keeps_the_saved_certificate_and_the_session(
        self, tmp_path: Path, backend: BackendSpy, failure: str,
    ) -> None:
        """Nova tentativa que falha deixa o certificado salvo e a sessão autenticada."""
        # Given
        use_case = AuthUseCase()
        old = service_account(client_email="antigo@x.example")
        use_case.configure(write_json(tmp_path, "antigo.json", old))
        if failure == "rejected":
            backend.answer(400, {"code": "DS04", "user_message": "u", "dev_message": "d"})
            path = write_json(tmp_path, "novo.json", service_account(client_email="novo@x.example"))
        else:
            path = write_bytes(tmp_path, "novo.json", b"nope")

        # When
        with pytest.raises(InvalidCertificateFileError):
            use_case.configure(path)

        # Then
        assert session.is_authenticated is True
        assert use_case.repository.read_credentials() == old


class TestAuthUseCaseClear:
    def test_clear_unauthenticates_the_session(self, tmp_path: Path, backend: BackendSpy) -> None:
        """Com certificado removido, a sessão deixa de ser autenticada."""
        # Given
        use_case = AuthUseCase()
        use_case.configure(write_json(tmp_path, "c.json", service_account()))

        # When
        removed = use_case.clear()

        # Then
        assert removed is True
        assert session.is_authenticated is False

    def test_clear_without_certificate_keeps_the_session(self, backend: BackendSpy) -> None:
        """Nada removido: a sessão fica como estava."""
        # Given
        session.is_authenticated = True

        # When
        removed = AuthUseCase().clear()

        # Then
        assert removed is False
        assert session.is_authenticated is True


class TestAuthUseCaseMeta:
    @pytest.mark.parametrize("action", ["configure", "clear"])
    def test_changed_certificate_takes_the_old_credentials_out_of_the_backend(
        self, tmp_path: Path, backend: BackendSpy, action: str,
    ) -> None:
        """Sem isso, o envio seguinte usaria a conta da Meta do certificado anterior."""
        # Given
        use_case = AuthUseCase()
        use_case.configure(write_json(tmp_path, "antigo.json", service_account()))
        session.is_meta_connected = True

        # When
        if action == "configure":
            use_case.configure(write_json(tmp_path, "novo.json", service_account()))
        else:
            use_case.clear()

        # Then
        assert backend.calls()[-1] == (HTTPMethod.DELETE, "/meta")
        assert session.is_meta_connected is False

    def test_failed_change_keeps_the_connection(self, tmp_path: Path, backend: BackendSpy) -> None:
        # Given
        session.is_meta_connected = True

        # When
        with pytest.raises(InvalidCertificateFileError):
            AuthUseCase().configure(write_bytes(tmp_path, "c.json", b"nope"))

        # Then
        assert backend.requests == []
        assert session.is_meta_connected is True

    def test_never_sent_has_nothing_to_take_out(self, tmp_path: Path, backend: BackendSpy) -> None:
        # When
        AuthUseCase().configure(write_json(tmp_path, "c.json", service_account()))

        # Then
        assert (HTTPMethod.DELETE, "/meta") not in backend.calls()
