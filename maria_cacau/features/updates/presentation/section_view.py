"""Seção Atualizações da tela de Configurações."""

from datetime import datetime

from mc_designsystem.components import (DSButton, DSButtonState, DSButtonType,
                                        DSButtonWidth, DSContainer,
                                        DSDetailList, DSDetailRow, DSImage,
                                        DSLabel, DSNotice, DSSectionHeader)
from mc_designsystem.tokens import LAYOUT, DSIcon, DSLabelStyle, DSStatusType
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from maria_cacau.assets import strings
from maria_cacau.core.app_info import AppChannel, AppInfo
from maria_cacau.core.helpers import format_datetime, format_relative_datetime
from maria_cacau.core.ids import UpdatesId

from ..domain.models import UpdateState, UpdateStatusModel
from ._labels import fitted_width

_LABEL_WIDTH = 160
_ROW_SPACING = 4
_CARD_MARGINS = (18, 16, 18, 16)
_SHADOW_BLEED = 8
_NOTICE_BUTTON_HEIGHT = 28


class UpdatesSectionView(QWidget):
    check_requested    = pyqtSignal()
    download_requested = pyqtSignal()
    install_requested  = pyqtSignal()

    def __init__(self, enabled: bool) -> None:
        super().__init__()
        self._enabled = enabled
        self._notice_state: UpdateState | None = None
        self._percent: DSLabel | None = None
        self._setup_ui()
        self.show_status(UpdateStatusModel())

    ## MARK: - Life Cycle

    def _setup_ui(self) -> None:
        self._setup_components()
        self._setup_layout()
        self._setup_actions()

    def _setup_components(self) -> None:
        # Título da seção
        self._header = DSSectionHeader(strings.UPDATES_SECTION_TITLE)

        # Card com versão, canal, última verificação e o botão de verificar
        self._card = DSContainer(identifier=UpdatesId.SECTION)
        self._details = DSDetailList(
            label_width=_LABEL_WIDTH, row_spacing=_ROW_SPACING, identifier=UpdatesId.DETAILS
        )
        self._but_check = DSButton(
            strings.UPDATES_BTN_CHECK,
            DSButtonType.SECONDARY,
            DSButtonWidth.AUTO,
            identifier=UpdatesId.CHECK,
        )

        # Faixa com a situação atual e a ação dela
        self._notice = DSNotice("", identifier=UpdatesId.NOTICE)

        # Motivo do botão desativado na versão de desenvolvimento
        self._dev_note = DSLabel(strings.UPDATES_DEV_NOTE, DSLabelStyle.body_muted)

    def _setup_layout(self) -> None:
        top = QHBoxLayout()
        top.setSpacing(LAYOUT.space16)
        top.addWidget(self._details, 1, Qt.AlignmentFlag.AlignVCenter)
        top.addWidget(self._but_check, 0, Qt.AlignmentFlag.AlignBottom)

        card = QVBoxLayout(self._card)
        card.setContentsMargins(*_CARD_MARGINS)
        card.setSpacing(LAYOUT.space16)
        card.addLayout(top)
        card.addWidget(self._notice)
        card.addWidget(self._dev_note)

        root = QVBoxLayout(self)
        root.setContentsMargins(_SHADOW_BLEED, 0, _SHADOW_BLEED, _SHADOW_BLEED)
        root.setSpacing(LAYOUT.space16)
        root.addWidget(self._header)
        root.addWidget(self._card)

    def _setup_actions(self) -> None:
        self._but_check.set_action(self.check_requested.emit)

    ## MARK: - Private

    def _notice_button(self, text: str, type: DSButtonType, signal) -> DSButton:
        button = DSButton(
            text, type, DSButtonWidth.AUTO, height=_NOTICE_BUTTON_HEIGHT, identifier=UpdatesId.NOTICE_ACTION
        )
        button.set_action(signal.emit)
        return button

    def _set_notice(
        self,
        text: str,
        status: DSStatusType | None = None,
        icon: DSIcon = DSIcon.INFO,
        trailing: QWidget | None = None,
    ) -> None:
        self._notice.set_text(text)
        self._notice.set_status(status)
        self._notice.set_image(DSImage.from_icon(icon))
        self._notice.set_trailing(trailing)
        self._notice.setVisible(True)

    def _show_notice(self, status: UpdateStatusModel) -> None:
        state = status.state
        version = status.release.version if status.release else ""
        self._percent = None
        match state:
            case UpdateState.CHECKING:
                self._set_notice(strings.UPDATES_NOTICE_CHECKING)
            case UpdateState.UP_TO_DATE:
                self._set_notice(strings.UPDATES_NOTICE_UP_TO_DATE, DSStatusType.SUCCESS, DSIcon.CHECK_CIRCLE)
            case UpdateState.AVAILABLE:
                self._set_notice(
                    strings.UPDATES_NOTICE_AVAILABLE.format(version=version),
                    DSStatusType.WARNING,
                    trailing=self._notice_button(
                        strings.UPDATES_BTN_DOWNLOAD, DSButtonType.PRIMARY, self.download_requested
                    ),
                )
            case UpdateState.DOWNLOADING:
                # O DSLabel corta o texto na largura em que nasceu: sem reservar espaço, viraria "…".
                self._percent = DSLabel("", DSLabelStyle.caption_strong)
                self._percent.setFixedWidth(fitted_width(self._percent, strings.UPDATES_PERCENT.format(percent=100)))
                self._percent.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self._set_notice(
                    strings.UPDATES_NOTICE_DOWNLOADING.format(version=version), trailing=self._percent
                )
            case UpdateState.READY:
                self._set_notice(
                    strings.UPDATES_NOTICE_READY.format(version=version),
                    DSStatusType.WARNING,
                    DSIcon.CHECK_CIRCLE,
                    self._notice_button(
                        strings.UPDATES_BTN_INSTALL, DSButtonType.PRIMARY, self.install_requested
                    ),
                )
            case UpdateState.WAITING:
                self._set_notice(strings.UPDATES_NOTICE_WAITING)
            case UpdateState.INSTALLING:
                self._set_notice(strings.UPDATES_NOTICE_INSTALLING)
            case _ if status.failed:
                signal = (
                    self.install_requested
                    if state is UpdateState.INSTALL_FAILED
                    else self.download_requested
                )
                self._set_notice(
                    state.failure_text,
                    DSStatusType.ERROR,
                    DSIcon.X_CIRCLE,
                    self._notice_button(strings.UPDATES_BTN_RETRY, DSButtonType.DESTRUCTIVE, signal),
                )
            case _:
                self._notice.setVisible(False)

    ## MARK: - Public

    def show_details(self, info: AppInfo, last_check: datetime | None) -> None:
        if info.channel is AppChannel.STABLE:
            checked = format_relative_datetime(last_check) if last_check else strings.UPDATES_NEVER_CHECKED
            rows = [
                DSDetailRow(strings.UPDATES_ROW_VERSION, info.version, value_style=DSLabelStyle.mono),
                DSDetailRow(strings.UPDATES_ROW_CHANNEL, strings.UPDATES_CHANNEL_STABLE),
                DSDetailRow(strings.UPDATES_ROW_LAST_CHECK, checked),
            ]
        else:
            rows = [
                DSDetailRow(strings.UPDATES_ROW_VERSION, info.version, value_style=DSLabelStyle.mono),
                DSDetailRow(strings.UPDATES_ROW_CHANNEL, strings.UPDATES_CHANNEL_DEV),
            ]
            if info.branch:
                rows.append(DSDetailRow(strings.UPDATES_ROW_BRANCH, info.branch, value_style=DSLabelStyle.mono))
            if info.commit:
                rows.append(DSDetailRow(strings.UPDATES_ROW_COMMIT, info.commit, value_style=DSLabelStyle.mono))
            if info.built_at:
                rows.append(DSDetailRow(strings.UPDATES_ROW_BUILT_AT, format_datetime(info.built_at)))
        self._details.set_rows(rows)

    def show_status(self, status: UpdateStatusModel) -> None:
        """No download só o percentual muda: o aviso não é recriado a cada leitura de progresso."""
        if not self._enabled:
            self._but_check.update_state(DSButtonState.DISABLED)
            self._notice.setVisible(False)
            self._dev_note.setVisible(True)
            return
        self._dev_note.setVisible(False)
        if status.state is not self._notice_state:
            self._notice_state = status.state
            self._show_notice(status)
        if self._percent is not None:
            self._percent.setText(strings.UPDATES_PERCENT.format(percent=status.percent))
        busy = status.state in (UpdateState.DOWNLOADING, UpdateState.WAITING, UpdateState.INSTALLING)
        self._but_check.update_state(
            DSButtonState.LOADING if status.state is UpdateState.CHECKING
            else DSButtonState.DISABLED if busy
            else DSButtonState.DEFAULT
        )
