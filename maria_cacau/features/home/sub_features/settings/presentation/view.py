"""View da feature Configurações: planilhas conectadas, certificado de acesso e ajuda."""

from collections.abc import Callable, Sequence

from mc_designsystem.components import (DSButton, DSButtonState, DSButtonType,
                                        DSButtonWidth, DSCellKind, DSContainer,
                                        DSDetailList, DSDetailRow,
                                        DSEmptyState, DSImage, DSLabel,
                                        DSNotice, DSScrollArea,
                                        DSSectionHeader, DSTable, DSTableBadge,
                                        DSTableColumn, DSTextInput)
from mc_designsystem.helpers import ds_part_name
from mc_designsystem.tokens import LAYOUT, DSIcon, DSLabelStyle, DSStatusType
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from maria_cacau import __app_name__, __company__, __copyright__
from maria_cacau.assets import strings
from maria_cacau.core.ids import SettingsId

from ..domain.models import (CertificateModel, CertificateRowModel,
                             SettingsScreenModel, SheetRowModel)

_LABEL_WIDTH = 160
_ROW_SPACING = 4
_CARD_MARGINS = (18, 16, 18, 16)
_NAME_FIELD_WIDTH = 260
_STATUS_COLUMN_WIDTH = 150
_ACTIONS_GAP = 7
_TABLE_BUTTON_HEIGHT = 26
_SHADOW_BLEED = 8
_HELP_BUTTON_WIDTH = 200

_ACTIONS_KEY = "actions"
_BUTTON_WIDTH = DSButtonWidth.AUTO


class SettingsView(QWidget):
    connect_requested            = pyqtSignal()
    connect_submitted            = pyqtSignal(str, str)  # link, nome
    connect_cancelled            = pyqtSignal()
    use_requested                = pyqtSignal(str)       # sheet_id
    rename_requested             = pyqtSignal(str, str)  # sheet_id, nome atual
    rename_submitted             = pyqtSignal(str, str)  # sheet_id, novo nome
    rename_cancelled             = pyqtSignal()
    remove_requested             = pyqtSignal(str, str)  # sheet_id, nome
    select_certificate_requested = pyqtSignal()
    clear_certificate_requested  = pyqtSignal()
    documentation_requested      = pyqtSignal()
    report_problem_requested     = pyqtSignal()

    def __init__(self, updates: QWidget) -> None:
        super().__init__()
        self._updates = updates
        self._setup_ui()

    ## MARK: - Life Cycle

    def _setup_ui(self) -> None:
        self._setup_components()
        self._setup_layout()
        self._setup_actions()

    def _setup_components(self) -> None:
        self._sheets = _SheetsSection()
        self._security = _SecuritySection()
        self._help = _HelpSection()

    def _setup_layout(self) -> None:
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(
            LAYOUT.space32 - _SHADOW_BLEED,
            LAYOUT.space24,
            LAYOUT.space32 - _SHADOW_BLEED,
            LAYOUT.space24 - _SHADOW_BLEED,
        )
        layout.setSpacing(LAYOUT.space24 - _SHADOW_BLEED)
        layout.addLayout(self._make_header())
        layout.addWidget(self._updates)
        layout.addWidget(self._sheets)
        layout.addWidget(self._security)
        layout.addWidget(self._help)
        layout.addStretch(1)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(DSScrollArea(content))

    def _setup_actions(self) -> None:
        self._sheets.connect_requested.connect(self.connect_requested)
        self._sheets.connect_submitted.connect(self.connect_submitted)
        self._sheets.connect_cancelled.connect(self.connect_cancelled)
        self._sheets.use_requested.connect(self.use_requested)
        self._sheets.rename_requested.connect(self.rename_requested)
        self._sheets.rename_submitted.connect(self.rename_submitted)
        self._sheets.rename_cancelled.connect(self.rename_cancelled)
        self._sheets.remove_requested.connect(self.remove_requested)

        self._security.select_requested.connect(self.select_certificate_requested)
        self._security.clear_requested.connect(self.clear_certificate_requested)

        self._help.documentation_requested.connect(self.documentation_requested)
        self._help.report_problem_requested.connect(self.report_problem_requested)

    def _make_header(self) -> QVBoxLayout:
        header = QVBoxLayout()
        header.setContentsMargins(_SHADOW_BLEED, 0, _SHADOW_BLEED, _SHADOW_BLEED)
        header.setSpacing(LAYOUT.space4)
        header.addWidget(DSLabel(strings.SETTINGS_TITLE, DSLabelStyle.title))
        header.addWidget(DSLabel(strings.SETTINGS_SUBTITLE, DSLabelStyle.body_muted))
        return header

    ## MARK: - Public

    def show_screen(self, screen: SettingsScreenModel) -> None:
        self._sheets.show_sheets(screen.sheets)
        self._security.show_certificate(screen.certificate)

    def show_connect_form(self) -> None:
        self._sheets.show_connect_form()

    def hide_connect_form(self) -> None:
        self._sheets.hide_connect_form()

    def set_link_error(self, message: str) -> None:
        self._sheets.set_link_error(message)

    def set_name_error(self, message: str) -> None:
        self._sheets.set_name_error(message)

    def show_existing_notice(self, sheet_id: str, name: str) -> None:
        self._sheets.show_existing_notice(sheet_id, name)

    def show_rename_form(self, sheet_id: str, name: str) -> None:
        self._sheets.show_rename_form(sheet_id, name)

    def hide_rename_form(self) -> None:
        self._sheets.hide_rename_form()

    def set_rename_error(self, message: str) -> None:
        self._sheets.set_rename_error(message)

    def set_busy(self, busy: bool) -> None:
        self._sheets.set_busy(busy)


class _SheetFormCard(DSContainer):
    """Card de formulário com título, campos, aviso opcional e linha Salvar/Cancelar."""

    submitted = pyqtSignal()
    cancelled = pyqtSignal()

    def __init__(
        self,
        title: str,
        fields: Sequence[DSTextInput],
        notice: QWidget | None = None,
        identifier: str | None = None,
        save_id: str | None = None,
        cancel_id: str | None = None,
    ) -> None:
        super().__init__(identifier=identifier)
        self._title_text = title
        self._save_id = save_id
        self._cancel_id = cancel_id
        self._fields = list(fields)
        self._notice = notice
        self._setup_ui()

    ## MARK: - Life Cycle

    def _setup_ui(self) -> None:
        self._setup_components()
        self._setup_layout()
        self._setup_actions()

    def _setup_components(self) -> None:
        self._title = DSLabel(self._title_text, DSLabelStyle.overline)
        self._but_save = DSButton(
            strings.BTN_SALVAR, DSButtonType.PRIMARY, _BUTTON_WIDTH, identifier=self._save_id
        )
        self._but_cancel = DSButton(
            strings.BTN_CANCELAR, DSButtonType.SECONDARY, _BUTTON_WIDTH, identifier=self._cancel_id
        )

    def _setup_layout(self) -> None:
        card_layout = QVBoxLayout(self)
        card_layout.setContentsMargins(*_CARD_MARGINS)
        card_layout.setSpacing(LAYOUT.space16)
        card_layout.addWidget(self._title)
        if self._notice is not None:
            card_layout.addWidget(self._notice)

        fields = QHBoxLayout()
        fields.setSpacing(LAYOUT.space14)
        for index, field in enumerate(self._fields):
            stretch = 1 if index == 0 and len(self._fields) > 1 else 0
            fields.addWidget(field, stretch, Qt.AlignmentFlag.AlignTop)
        if len(self._fields) == 1:
            fields.addStretch(1)
        card_layout.addLayout(fields)

        buttons = QHBoxLayout()
        buttons.setSpacing(_ACTIONS_GAP)
        buttons.addStretch(1)
        buttons.addWidget(self._but_save)
        buttons.addWidget(self._but_cancel)
        card_layout.addLayout(buttons)

    def _setup_actions(self) -> None:
        self._but_save.set_action(self.submitted.emit)
        self._but_cancel.set_action(self.cancelled.emit)
        for field in self._fields:
            field.submitted.connect(lambda _: self.submitted.emit())

    ## MARK: - Public

    def set_busy(self, busy: bool) -> None:
        self._but_save.update_state(DSButtonState.LOADING if busy else DSButtonState.DEFAULT)
        for field in self._fields:
            field.set_enabled(not busy)


class _SecuritySection(QWidget):
    """Seção Segurança: detalhes do certificado ou estado vazio com a ação de selecionar."""

    select_requested = pyqtSignal()
    clear_requested  = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self._setup_ui()

    ## MARK: - Life Cycle

    def _setup_ui(self) -> None:
        self._setup_components()
        self._setup_layout()
        self._setup_actions()

    def _setup_components(self) -> None:
        self._header = DSSectionHeader(strings.SETTINGS_SECTION_SECURITY)
        self._cert_details = DSDetailList(
            label_width=_LABEL_WIDTH, row_spacing=_ROW_SPACING, identifier=SettingsId.CERT_DETAILS
        )
        self._but_select_cert = DSButton(
            strings.SETTINGS_BTN_SELECT_CERT,
            DSButtonType.SECONDARY,
            _BUTTON_WIDTH,
            identifier=SettingsId.CERT_SELECT,
        )
        self._but_clear_cert = DSButton(
            strings.SETTINGS_BTN_CLEAR_CERT,
            DSButtonType.DESTRUCTIVE,
            _BUTTON_WIDTH,
            identifier=SettingsId.CERT_CLEAR,
        )
        self._cert_card = DSContainer(identifier=SettingsId.CERT_CARD)

        self._but_pick_cert = DSButton(
            strings.SETTINGS_BTN_SELECT_CERT,
            DSButtonType.PRIMARY,
            _BUTTON_WIDTH,
            identifier=SettingsId.CERT_PICK,
        )
        self._cert_empty_state = DSEmptyState(
            strings.SETTINGS_CERT_EMPTY_TITLE,
            strings.SETTINGS_CERT_EMPTY_MESSAGE,
            image=DSImage.from_icon(DSIcon.WARNING),
            bordered=True,
            actions=[self._but_pick_cert],
            identifier=SettingsId.CERT_EMPTY,
        )

    def _setup_layout(self) -> None:
        cert_layout = QHBoxLayout(self._cert_card)
        cert_layout.setContentsMargins(*_CARD_MARGINS)
        cert_layout.setSpacing(LAYOUT.space16)
        cert_layout.addWidget(self._cert_details, 1, Qt.AlignmentFlag.AlignVCenter)
        cert_layout.addWidget(self._but_select_cert, 0, Qt.AlignmentFlag.AlignBottom)
        cert_layout.addWidget(self._but_clear_cert, 0, Qt.AlignmentFlag.AlignBottom)

        root = QVBoxLayout(self)
        root.setContentsMargins(_SHADOW_BLEED, 0, _SHADOW_BLEED, _SHADOW_BLEED)
        root.setSpacing(LAYOUT.space16)
        root.addWidget(self._header)
        root.addWidget(self._cert_card)
        root.addWidget(self._cert_empty_state)

    def _setup_actions(self) -> None:
        self._but_select_cert.set_action(self.select_requested.emit)
        self._but_clear_cert.set_action(self.clear_requested.emit)
        self._but_pick_cert.set_action(self.select_requested.emit)

    ## MARK: - Private

    @staticmethod
    def _detail_row(row: CertificateRowModel) -> DSDetailRow:
        style = DSLabelStyle.mono if row.mono else DSLabelStyle.body
        return DSDetailRow(row.label, row.value, value_style=style)

    ## MARK: - Public

    def show_certificate(self, certificate: CertificateModel) -> None:
        self._cert_card.setVisible(certificate.configured)
        self._cert_empty_state.setVisible(not certificate.configured)
        self._cert_details.set_rows([self._detail_row(r) for r in certificate.rows])


class _HelpSection(QWidget):
    """Seção Ajuda: links de documentação e de problemas e os dados do app."""

    documentation_requested  = pyqtSignal()
    report_problem_requested = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self._setup_ui()

    ## MARK: - Life Cycle

    def _setup_ui(self) -> None:
        self._setup_components()
        self._setup_layout()
        self._setup_actions()

    def _setup_components(self) -> None:
        # Cabeçalho e cartão da seção
        self._header = DSSectionHeader(strings.SETTINGS_SECTION_HELP)
        self._card = DSContainer()

        # Ações que abrem o navegador
        self._but_documentation = DSButton(
            strings.SETTINGS_BTN_DOCUMENTATION,
            DSButtonType.SECONDARY,
            identifier=SettingsId.HELP_DOCUMENTATION,
        )
        self._but_report = DSButton(
            strings.SETTINGS_BTN_REPORT_PROBLEM,
            DSButtonType.SECONDARY,
            identifier=SettingsId.HELP_REPORT_PROBLEM,
        )
        self._but_documentation.setFixedWidth(_HELP_BUTTON_WIDTH)
        self._but_report.setFixedWidth(_HELP_BUTTON_WIDTH)

        # Sobre o app
        self._about_title = DSLabel(strings.SETTINGS_ABOUT_TITLE, DSLabelStyle.body_strong)
        self._about_details = DSDetailList(
            [
                DSDetailRow(strings.SETTINGS_ABOUT_NAME, __app_name__),
                DSDetailRow(strings.SETTINGS_ABOUT_COMPANY, __company__),
            ],
            label_width=_LABEL_WIDTH,
            row_spacing=_ROW_SPACING,
            identifier=SettingsId.ABOUT_DETAILS,
        )
        self._copyright = DSLabel(__copyright__, DSLabelStyle.overline)

    def _setup_layout(self) -> None:
        card_layout = QVBoxLayout(self._card)
        card_layout.setContentsMargins(*_CARD_MARGINS)
        card_layout.setSpacing(LAYOUT.space16)
        card_layout.addLayout(self._make_link_row(
            strings.SETTINGS_DOCUMENTATION_TITLE,
            strings.SETTINGS_DOCUMENTATION_MESSAGE,
            self._but_documentation,
        ))
        card_layout.addLayout(self._make_link_row(
            strings.SETTINGS_REPORT_PROBLEM_TITLE,
            strings.SETTINGS_REPORT_PROBLEM_MESSAGE,
            self._but_report,
        ))

        about = QVBoxLayout()
        about.setContentsMargins(0, LAYOUT.space8, 0, 0)
        about.setSpacing(LAYOUT.space8)
        about.addWidget(self._about_title)
        about.addWidget(self._about_details)
        about.addWidget(self._copyright)
        card_layout.addLayout(about)

        root = QVBoxLayout(self)
        root.setContentsMargins(_SHADOW_BLEED, 0, _SHADOW_BLEED, _SHADOW_BLEED)
        root.setSpacing(LAYOUT.space16)
        root.addWidget(self._header)
        root.addWidget(self._card)

    def _setup_actions(self) -> None:
        self._but_documentation.set_action(self.documentation_requested.emit)
        self._but_report.set_action(self.report_problem_requested.emit)

    ## MARK: - Private

    @staticmethod
    def _make_link_row(title: str, message: str, button: DSButton) -> QHBoxLayout:
        texts = QVBoxLayout()
        texts.setSpacing(LAYOUT.space4)
        texts.addWidget(DSLabel(title, DSLabelStyle.body_strong))
        texts.addWidget(DSLabel(message, DSLabelStyle.body_muted))

        row = QHBoxLayout()
        row.setSpacing(LAYOUT.space16)
        row.addLayout(texts, 1)
        row.addWidget(button, 0, Qt.AlignmentFlag.AlignVCenter)
        return row


class _SheetsSection(QWidget):
    """Seção Planilhas: tabela, estado vazio e formulários de conectar e renomear."""

    connect_requested = pyqtSignal()
    connect_submitted = pyqtSignal(str, str)  # link, nome
    connect_cancelled = pyqtSignal()
    use_requested     = pyqtSignal(str)       # sheet_id
    rename_requested  = pyqtSignal(str, str)  # sheet_id, nome atual
    rename_submitted  = pyqtSignal(str, str)  # sheet_id, novo nome
    rename_cancelled  = pyqtSignal()
    remove_requested  = pyqtSignal(str, str)  # sheet_id, nome

    def __init__(self) -> None:
        super().__init__()
        self._renaming_id: str | None = None
        self._setup_ui()

    ## MARK: - Life Cycle

    def _setup_ui(self) -> None:
        self._setup_components()
        self._setup_layout()
        self._setup_actions()

    def _setup_components(self) -> None:
        self._header = DSSectionHeader(strings.SETTINGS_SECTION_SHEETS)
        self._but_connect = DSButton(
            strings.SETTINGS_BTN_CONNECT,
            DSButtonType.PRIMARY,
            _BUTTON_WIDTH,
            image=DSImage.from_icon(DSIcon.PLUS),
            identifier=SettingsId.CONNECT,
        )
        self._header.add_action(self._but_connect)

        self._exists_notice = DSNotice(
            "",
            image=DSImage.from_icon(DSIcon.WARNING),
            status=DSStatusType.WARNING,
            identifier=SettingsId.EXISTS_NOTICE,
        )
        self._link = DSTextInput(
            strings.SETTINGS_FIELD_LINK,
            placeholder=strings.DLG_CONECTAR_PLACEHOLDER_LINK,
            identifier=SettingsId.LINK,
        )
        self._name = DSTextInput(
            strings.SETTINGS_FIELD_NAME,
            placeholder=strings.SETTINGS_PLACEHOLDER_NAME,
            identifier=SettingsId.NAME,
        )
        self._name.setFixedWidth(_NAME_FIELD_WIDTH)
        self._connect_card = _SheetFormCard(
            strings.SETTINGS_CONNECT_TITLE,
            [self._link, self._name],
            notice=self._exists_notice,
            identifier=SettingsId.CONNECT_FORM,
            save_id=SettingsId.CONNECT_SAVE,
            cancel_id=SettingsId.CONNECT_CANCEL,
        )

        self._new_name = DSTextInput(strings.SETTINGS_FIELD_NEW_NAME, identifier=SettingsId.NEW_NAME)
        self._new_name.setFixedWidth(_NAME_FIELD_WIDTH)
        self._rename_card = _SheetFormCard(
            strings.SETTINGS_RENAME_TITLE,
            [self._new_name],
            identifier=SettingsId.RENAME_FORM,
            save_id=SettingsId.RENAME_SAVE,
            cancel_id=SettingsId.RENAME_CANCEL,
        )

        self._table = DSTable([
            DSTableColumn(strings.SETTINGS_COLUMN_NAME, width=_LABEL_WIDTH, style=DSLabelStyle.body_strong),
            DSTableColumn(strings.SETTINGS_COLUMN_ID, DSCellKind.MONO, stretch=True),
            DSTableColumn(strings.SETTINGS_COLUMN_STATUS, DSCellKind.BADGE, width=_STATUS_COLUMN_WIDTH),
            DSTableColumn(
                strings.SETTINGS_COLUMN_ACTIONS,
                DSCellKind.WIDGET,
                align=Qt.AlignmentFlag.AlignRight,
                key=_ACTIONS_KEY,
            ),
        ], identifier=SettingsId.TABLE)
        self._sheets_empty = DSEmptyState(
            strings.SETTINGS_SHEETS_EMPTY_TITLE,
            strings.SETTINGS_SHEETS_EMPTY_MESSAGE,
            image=DSImage.from_icon(DSIcon.SETTINGS),
            bordered=True,
            identifier=SettingsId.SHEETS_EMPTY,
        )

    def _setup_layout(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(_SHADOW_BLEED, 0, _SHADOW_BLEED, _SHADOW_BLEED)
        root.setSpacing(LAYOUT.space16)
        root.addWidget(self._header)
        root.addWidget(self._connect_card)
        root.addWidget(self._rename_card)
        root.addWidget(self._table)
        root.addWidget(self._sheets_empty)

        self.hide_connect_form()
        self.hide_rename_form()

    def _setup_actions(self) -> None:
        self._but_connect.set_action(self.connect_requested.emit)
        self._link.text_changed.connect(lambda _: self._clear_link_feedback())
        self._name.text_changed.connect(lambda _: self._name.set_status(None))
        self._connect_card.submitted.connect(self._emit_connect)
        self._connect_card.cancelled.connect(self.connect_cancelled)
        self._new_name.text_changed.connect(lambda _: self._new_name.set_status(None))
        self._rename_card.submitted.connect(self._emit_rename)
        self._rename_card.cancelled.connect(self.rename_cancelled)

    ## MARK: - Private

    @staticmethod
    def _action_button(
        text: str,
        type: DSButtonType,
        callback: Callable[[], None],
        enabled: bool = True,
        height: int | None = None,
        identifier: str | None = None,
    ) -> DSButton:
        button = DSButton(text, type, _BUTTON_WIDTH, height=height, identifier=identifier)
        button.set_action(callback)
        if not enabled:
            button.update_state(DSButtonState.DISABLED)
        return button

    def _make_actions(self, row: SheetRowModel) -> QWidget:
        actions = QWidget()
        layout = QHBoxLayout(actions)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(_ACTIONS_GAP)
        layout.addWidget(self._action_button(
            strings.SETTINGS_BTN_USE,
            DSButtonType.SECONDARY,
            lambda: self.use_requested.emit(row.sheet_id),
            enabled=not row.active,
            height=_TABLE_BUTTON_HEIGHT,
            identifier=ds_part_name(SettingsId.SHEET_USE, row.sheet_id),
        ))
        layout.addWidget(self._action_button(
            strings.SETTINGS_BTN_RENAME,
            DSButtonType.SECONDARY,
            lambda: self.rename_requested.emit(row.sheet_id, row.name),
            height=_TABLE_BUTTON_HEIGHT,
            identifier=ds_part_name(SettingsId.SHEET_RENAME, row.sheet_id),
        ))
        layout.addWidget(self._action_button(
            strings.SETTINGS_BTN_REMOVE,
            DSButtonType.DESTRUCTIVE,
            lambda: self.remove_requested.emit(row.sheet_id, row.name),
            height=_TABLE_BUTTON_HEIGHT,
            identifier=ds_part_name(SettingsId.SHEET_REMOVE, row.sheet_id),
        ))
        return actions

    def _table_row(self, row: SheetRowModel) -> tuple:
        badge = DSTableBadge(strings.SETTINGS_BADGE_IN_USE, DSStatusType.SUCCESS) if row.active else ""
        return (row.name, row.sheet_id, badge, self._make_actions(row))

    def _emit_connect(self) -> None:
        self.connect_submitted.emit(self._link.text, self._name.text)

    def _emit_rename(self) -> None:
        if self._renaming_id is not None:
            self.rename_submitted.emit(self._renaming_id, self._new_name.text)

    def _clear_link_feedback(self) -> None:
        self._link.set_status(None)
        self._exists_notice.setVisible(False)

    def _sync_connect_enabled(self) -> None:
        form_open = self._connect_card.isVisibleTo(self) or self._rename_card.isVisibleTo(self)
        self._but_connect.update_state(
            DSButtonState.DISABLED if form_open else DSButtonState.DEFAULT
        )

    ## MARK: - Public

    def show_sheets(self, rows: list[SheetRowModel]) -> None:
        self._table.setVisible(bool(rows))
        self._sheets_empty.setVisible(not rows)
        self._table.set_rows([self._table_row(row) for row in rows])

    def show_connect_form(self) -> None:
        self.hide_rename_form()
        self._link.set_text("")
        self._name.set_text("")
        self._clear_link_feedback()
        self._name.set_status(None)
        self._connect_card.setVisible(True)
        self._sync_connect_enabled()

    def hide_connect_form(self) -> None:
        self._connect_card.setVisible(False)
        self.set_busy(False)
        self._sync_connect_enabled()

    def set_link_error(self, message: str) -> None:
        self._link.set_status(DSStatusType.ERROR, message)

    def set_name_error(self, message: str) -> None:
        self._name.set_status(DSStatusType.ERROR, message)

    def show_existing_notice(self, sheet_id: str, name: str) -> None:
        self._exists_notice.set_text(strings.SETTINGS_SHEET_EXISTS.format(name=name))
        self._exists_notice.set_trailing(self._action_button(
            strings.SETTINGS_BTN_RENAME,
            DSButtonType.SECONDARY,
            lambda: self.rename_requested.emit(sheet_id, name),
            identifier=SettingsId.EXISTS_RENAME,
        ))
        self._exists_notice.setVisible(True)

    def show_rename_form(self, sheet_id: str, name: str) -> None:
        self.hide_connect_form()
        self._renaming_id = sheet_id
        self._new_name.set_text(name)
        self._new_name.set_status(None)
        self._rename_card.setVisible(True)
        self._sync_connect_enabled()

    def hide_rename_form(self) -> None:
        self._renaming_id = None
        self._rename_card.setVisible(False)
        self.set_busy(False)
        self._sync_connect_enabled()

    def set_rename_error(self, message: str) -> None:
        self._new_name.set_status(DSStatusType.ERROR, message)

    def set_busy(self, busy: bool) -> None:
        self._connect_card.set_busy(busy)
        self._rename_card.set_busy(busy)
