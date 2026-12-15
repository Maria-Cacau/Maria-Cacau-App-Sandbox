"""`SettingsUseCase`: o que a tela de Configurações mostra.

Cenários:
- verificar link: inválido, já salvo (devolve a planilha) e novo;
- planilhas: uma linha por planilha na ordem salva, só a em uso marcada, nenhuma marcada sem sessão;
- certificado: sem certificado, não configurado e sem linhas; com certificado, linhas de status e
  conta (campo ausente ou vazio vira "não informado"); linha do arquivo só quando o nome foi guardado.

Fora deste arquivo: textos exibidos e o desenho da tela (view).
"""

import json

import pytest

from maria_cacau.core import session
from maria_cacau.core.environment import DATA_DIR
from maria_cacau.core.storage import CacheStorage, SecurityStorage, StorageKey
from maria_cacau.features.home.sub_features.settings.domain.models import (
    CertificateModel, CertificateRowModel, LinkCheck, LinkCheckModel,
    SheetRowModel)
from maria_cacau.features.home.sub_features.settings.domain.use_case import \
    SettingsUseCase
from maria_cacau.features.sheets.domain.models import SheetModel
from tests.mocks.settings import (ACCOUNT, SHEET_URL, seed_certificate,
                                  seed_sheets)


def _save_certificate(credentials: dict) -> None:
    SecurityStorage().save(json.dumps(credentials), StorageKey.GOOGLE_CREDENTIALS)


class TestSettingsUseCaseCheckLink:
    @pytest.mark.parametrize("link", ["", "texto", "https://docs.google.com/document/d/abc/edit"])
    def test_invalid(self, link: str) -> None:
        """Sem `/spreadsheets/d/<id>` o link é inválido, esteja salvo ou não."""
        # Given
        seed_sheets([("A", "s1")])

        # When / Then
        assert SettingsUseCase().check_link(link) == LinkCheckModel(LinkCheck.INVALID)

    def test_existing_returns_the_saved_sheet(self) -> None:
        """Link já salvo devolve a planilha com o nome guardado."""
        # Given
        seed_sheets([("A", "s1"), ("B", "s2")])

        # When / Then
        assert SettingsUseCase().check_link(SHEET_URL.format("s2")) == LinkCheckModel(
            LinkCheck.EXISTING, SheetModel("B", "s2"),
        )

    def test_new(self) -> None:
        """Link válido que não está salvo é novo, sem planilha."""
        # Given
        seed_sheets([("A", "s1")])

        # When / Then
        assert SettingsUseCase().check_link(SHEET_URL.format("s9")) == LinkCheckModel(LinkCheck.NEW)


class TestSettingsUseCaseSheets:
    @pytest.mark.parametrize(("active", "flags"), [
        ("s1", [True, False, False]),
        ("s3", [False, False, True]),
        (None, [False, False, False]),
        ("s9", [False, False, False]),
    ])
    def test_only_the_sheet_in_use_is_marked(self, active: str | None, flags: list[bool]) -> None:
        """A marca vai só para a planilha em uso da sessão, na ordem salva."""
        # Given
        seed_sheets([("A", "s1"), ("B", "s2"), ("C", "s3")])
        session.active_sheet_id = active

        # When
        rows = SettingsUseCase().get_screen().sheets

        # Then
        assert rows == [
            SheetRowModel("s1", "A", flags[0]),
            SheetRowModel("s2", "B", flags[1]),
            SheetRowModel("s3", "C", flags[2]),
        ]

    def test_no_sheets_no_rows(self) -> None:
        """Sem planilhas, lista vazia."""
        # When / Then
        assert SettingsUseCase().get_screen().sheets == []


class TestSettingsUseCaseCertificate:
    def test_without_certificate(self) -> None:
        """Sem certificado: não configurado e sem linhas."""
        # When / Then
        assert SettingsUseCase().get_screen().certificate == CertificateModel(configured=False, rows=[])

    def test_with_certificate_shows_status_and_account(self) -> None:
        """Certificado salvo sem nome de arquivo: status e conta, sem linha do arquivo."""
        # Given
        seed_certificate()

        # When
        certificate = SettingsUseCase().get_screen().certificate

        # Then
        assert certificate == CertificateModel(configured=True, rows=[
            CertificateRowModel("Status", "Configurado"),
            CertificateRowModel("Conta", ACCOUNT, mono=True),
        ])

    @pytest.mark.parametrize("account", ["a@x.example", "b@y.example"])
    def test_account_is_the_client_email(self, account: str) -> None:
        """A conta mostrada é a do certificado, não um valor fixo."""
        # Given
        _save_certificate({"client_email": account})

        # When
        rows = SettingsUseCase().get_screen().certificate.rows

        # Then
        assert rows[1] == CertificateRowModel("Conta", account, mono=True)

    @pytest.mark.parametrize("credentials", [{"type": "service_account"}, {"client_email": ""}])
    def test_missing_account_is_not_informed(self, credentials: dict) -> None:
        """Sem e-mail (ausente ou vazio) a conta aparece como não informada."""
        # Given
        _save_certificate(credentials)

        # When
        rows = SettingsUseCase().get_screen().certificate.rows

        # Then
        assert rows[1] == CertificateRowModel("Conta", "não informado", mono=True)

    @pytest.mark.parametrize("name", ["certificado.json", "outro.json"])
    def test_file_name_adds_a_third_row(self, name: str) -> None:
        """Com nome de arquivo guardado, uma linha a mais com ele."""
        # Given
        seed_certificate()
        CacheStorage(DATA_DIR).save(name, StorageKey.GOOGLE_CREDENTIALS_FILE)

        # When
        rows = SettingsUseCase().get_screen().certificate.rows

        # Then
        assert rows[2:] == [CertificateRowModel("Arquivo", name, mono=True)]

    def test_empty_file_name_adds_no_row(self) -> None:
        """Nome de arquivo vazio não vira linha."""
        # Given
        seed_certificate()
        CacheStorage(DATA_DIR).save("", StorageKey.GOOGLE_CREDENTIALS_FILE)

        # When
        rows = SettingsUseCase().get_screen().certificate.rows

        # Then
        assert len(rows) == 2
