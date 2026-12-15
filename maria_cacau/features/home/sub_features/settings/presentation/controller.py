"""Controller da feature Configurações: conecta a view às ações de planilha e certificado e refaz a tela a cada mudança."""

from mc_designsystem.components import DSDialog, DSDialogModel
from mc_designsystem.tokens import DSStatusType
from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QFileDialog

from maria_cacau.assets import strings
from maria_cacau.core.bus import bus
from maria_cacau.core.error import ErrorModel
from maria_cacau.core.observability import observability
from maria_cacau.features.auth.domain.events import FeatureEvents as AuthObsEv
from maria_cacau.features.auth.domain.signals import signals as auth_signals
from maria_cacau.features.auth.presentation import AuthViewModel
from maria_cacau.features.sheets.domain.events import \
    FeatureEvents as SheetsObsEv
from maria_cacau.features.sheets.domain.signals import \
    signals as sheets_signals
from maria_cacau.features.sheets.presentation import SheetsViewModel
from maria_cacau.features.updates import UpdatesSectionController

from ..domain.models import LinkCheck, SettingsScreenModel
from ..domain.signals import signals
from .view import SettingsView
from .viewmodel import SettingsViewModel


class SettingsController:
    def __init__(self) -> None:
        self.updates         = UpdatesSectionController()
        self.view            = SettingsView(self.updates.view)
        self.viewmodel       = SettingsViewModel()
        self.auth_viewmodel  = AuthViewModel()
        self.sheets_viewmodel = SheetsViewModel()
        self._setup_actions()
        self.viewmodel.load()

    def _setup_actions(self) -> None:
        self.view.connect_requested.connect(self.view.show_connect_form)
        self.view.connect_cancelled.connect(self.view.hide_connect_form)
        self.view.connect_submitted.connect(self.on_connect)
        self.view.use_requested.connect(self.sheets_viewmodel.select)
        self.view.rename_requested.connect(self.view.show_rename_form)
        self.view.rename_cancelled.connect(self.view.hide_rename_form)
        self.view.rename_submitted.connect(self.on_rename)
        self.view.remove_requested.connect(self.on_remove)
        self.view.select_certificate_requested.connect(self.on_select_certificate)
        self.view.clear_certificate_requested.connect(self.on_clear_certificate)
        self.view.documentation_requested.connect(self.on_open_documentation)
        self.view.report_problem_requested.connect(self.on_report_problem)

        signals.screen_loaded.connect(self.handle_screen_loaded)
        signals.screen_failed.connect(self.handle_failure)
        auth_signals.error.connect(self.handle_auth_error)
        sheets_signals.error.connect(self.handle_sheets_error)

        bus.app_init_finished.connect(self.viewmodel.load)
        bus.credentials_configured.connect(self.handle_credentials_configured)
        bus.credentials_cleared.connect(self.handle_credentials_cleared)
        bus.sheet_connected.connect(self.handle_sheet_connected)
        bus.sheet_selected.connect(self.handle_sheet_selected)
        bus.sheet_renamed.connect(self.handle_sheet_renamed)
        bus.sheet_removed.connect(self.handle_sheet_removed)

    ## Ações

    def on_connect(self, link: str, name: str) -> None:
        link, name = link.strip(), name.strip()
        check = self.viewmodel.check_link(link)
        if check.result is LinkCheck.INVALID:
            self.view.set_link_error(strings.SETTINGS_LINK_INVALID)
            return
        if check.result is LinkCheck.EXISTING:
            self.view.show_existing_notice(check.sheet.sheet_id, check.sheet.name)
            return
        if not name:
            self.view.set_name_error(strings.SETTINGS_NAME_EMPTY)
            return
        self.view.set_busy(True)
        self.sheets_viewmodel.connect(link, name)

    def on_rename(self, sheet_id: str, new_name: str) -> None:
        new_name = new_name.strip()
        if not new_name:
            self.view.set_rename_error(strings.SETTINGS_NAME_EMPTY)
            return
        self.view.set_busy(True)
        self.sheets_viewmodel.update_name(sheet_id, new_name)

    def on_remove(self, sheet_id: str, name: str) -> None:
        model = DSDialogModel(
            strings.DLG_REMOVER_PLANILHA_TITULO.format(nome=name),
            strings.DLG_REMOVER_PLANILHA_MSG,
        )
        if DSDialog.confirm(self.view, model, strings.DLG_ACAO_REMOVER, destructive=True):
            self.sheets_viewmodel.remove(sheet_id)

    def on_select_certificate(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self.view, strings.DLG_CERT_TITULO, "", strings.DLG_CERT_FILTRO
        )
        if path:
            self.auth_viewmodel.configure(path)

    def on_clear_certificate(self) -> None:
        model = DSDialogModel(
            strings.DLG_LIMPAR_CERT_TITULO,
            strings.DLG_LIMPAR_CERT_MSG,
            DSStatusType.WARNING,
        )
        if DSDialog.confirm(self.view, model, strings.DLG_ACAO_LIMPAR, destructive=True):
            self.auth_viewmodel.clear()

    def on_open_documentation(self) -> None:
        QDesktopServices.openUrl(QUrl(strings.URL_DOCUMENTACAO))

    def on_report_problem(self) -> None:
        QDesktopServices.openUrl(QUrl(strings.URL_REPORTAR_PROBLEMA))

    ## Respostas

    def handle_screen_loaded(self, screen: SettingsScreenModel) -> None:
        self.view.show_screen(screen)

    def handle_failure(self, error: ErrorModel) -> None:
        DSDialog.message(self.view, error.to_popup())

    def handle_credentials_configured(self) -> None:
        self.viewmodel.load()
        observability.log(AuthObsEv.CERT_SET)

    def handle_credentials_cleared(self) -> None:
        self.viewmodel.load()
        observability.log(AuthObsEv.CERT_CLEAR)

    def handle_sheet_connected(self, _) -> None:
        self.view.hide_connect_form()
        self.viewmodel.load()
        observability.log(SheetsObsEv.SHEET_CONNECTED)

    def handle_sheet_selected(self, _) -> None:
        self.viewmodel.load()
        observability.log(SheetsObsEv.SHEET_SELECTED)

    def handle_sheet_renamed(self, _) -> None:
        self.view.hide_rename_form()
        self.viewmodel.load()
        observability.log(SheetsObsEv.SHEET_RENAMED)

    def handle_sheet_removed(self, _) -> None:
        self.viewmodel.load()
        observability.log(SheetsObsEv.SHEET_REMOVED)

    def handle_auth_error(self, error: ErrorModel) -> None:
        DSDialog.message(self.view, error.to_popup())
        observability.log(AuthObsEv.CERT_ERROR, code=error.code)

    def handle_sheets_error(self, error: ErrorModel) -> None:
        self.view.set_busy(False)
        DSDialog.message(self.view, error.to_popup())
        observability.log(SheetsObsEv.SHEET_ERROR, code=error.code)
