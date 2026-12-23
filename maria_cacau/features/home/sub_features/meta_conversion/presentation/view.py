"""View da feature Meta Conversion: busca de um pedido, situação do envio e botão de envio."""

from typing import override

from mc_designsystem.components import (
    DSButton,
    DSButtonState,
    DSButtonType,
    DSContainer,
    DSDetailList,
    DSDetailRow,
    DSEmptyState,
    DSImage,
    DSInputGroup,
    DSLabel,
    DSNotice,
    DSScrollArea,
    DSSectionHeader,
    DSTextInput,
)
from mc_designsystem.tokens import LAYOUT, DSIcon, DSLabelStyle, DSStatusType
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtGui import QShowEvent
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from maria_cacau.assets import strings
from maria_cacau.core.ids import MetaId

from ..domain.models import (
    ConversionNoticeModel,
    ConversionRowModel,
    ConversionScreenModel,
    NoticeLevel,
)

_ROW_SPACING = 4
_LABEL_WIDTH = 180
_PANEL_SIDE_MARGIN = 18

_STATUS = {
    NoticeLevel.SUCCESS: (DSStatusType.SUCCESS, DSIcon.CHECK_CIRCLE),
    NoticeLevel.WARNING: (DSStatusType.WARNING, DSIcon.WARNING),
    NoticeLevel.ERROR:   (DSStatusType.ERROR,   DSIcon.X_CIRCLE),
}


class MetaConversionView(QWidget):
    opened           = pyqtSignal()
    search_requested = pyqtSignal()
    send_requested   = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self._setup_ui()

    ## MARK: - Life Cycle

    @override
    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        # `spontaneous` é o sistema devolvendo a janela (minimizada, por exemplo), não a entrada na área.
        if not event.spontaneous():
            self.opened.emit()

    def _setup_ui(self) -> None:
        self._setup_components()
        self._setup_layout()
        self._setup_actions()
        self.show_placeholder()

    def _setup_components(self) -> None:
        # Input group (filtro)
        self._number = DSTextInput(
            strings.META_FIELD_NUMBER,
            placeholder=strings.DLG_META_PLACEHOLDER,
            identifier=MetaId.NUMBER,
        )

        self._but_search = DSButton(
            strings.BTN_BUSCAR,
            DSButtonType.PRIMARY,
            image=DSImage.from_icon(DSIcon.SEARCH),
            identifier=MetaId.SEARCH,
        )

        self._filters = DSInputGroup(inputs=[self._number], actions=[self._but_search])
        self._filters.set_submit_action(self._but_search)

        # Estado vazio
        self._empty_state = DSEmptyState(
            strings.META_EMPTY_TITLE,
            strings.META_EMPTY_MESSAGE,
            image=DSImage.from_icon(DSIcon.SEARCH),
            identifier=MetaId.EMPTY_STATE,
        )

        # Situação
        self._section = DSSectionHeader(strings.META_SECTION_STATUS)
        self._panel = DSContainer()
        self._notice = DSNotice("", identifier=MetaId.NOTICE)
        self._order_list = DSDetailList(
            label_width=_LABEL_WIDTH, row_spacing=_ROW_SPACING, identifier=MetaId.ORDER
        )
        self._data_list = DSDetailList(
            title=strings.META_SECTION_DATA,
            label_width=_LABEL_WIDTH,
            row_spacing=_ROW_SPACING,
            identifier=MetaId.DATA,
        )
        self._note = DSLabel("", DSLabelStyle.body_muted, identifier=MetaId.NOTE)
        self._note.setWordWrap(True)

        self._but_send = DSButton(
            strings.BTN_ENVIAR_META, DSButtonType.PRIMARY, identifier=MetaId.SEND
        )

    def _setup_layout(self) -> None:
        panel_layout = QVBoxLayout(self._panel)
        panel_layout.setContentsMargins(
            _PANEL_SIDE_MARGIN, LAYOUT.space16, _PANEL_SIDE_MARGIN, LAYOUT.space16
        )
        panel_layout.setSpacing(LAYOUT.space16)
        panel_layout.addWidget(self._notice)
        panel_layout.addWidget(self._order_list)
        panel_layout.addWidget(self._data_list)
        panel_layout.addWidget(self._note)

        self._footer = QWidget()
        footer = QHBoxLayout(self._footer)
        footer.setContentsMargins(0, 0, 0, 0)
        footer.addStretch(1)
        footer.addWidget(self._but_send)

        self._result = QWidget()
        result_layout = QVBoxLayout(self._result)
        result_layout.setContentsMargins(0, 0, 0, 0)
        result_layout.setSpacing(LAYOUT.space16)
        result_layout.addWidget(self._section)
        result_layout.addWidget(self._panel)
        result_layout.addWidget(self._footer)

        content = QWidget()

        layout = QVBoxLayout(content)
        layout.setContentsMargins(
            LAYOUT.space32, LAYOUT.space24, LAYOUT.space32, LAYOUT.space24
        )
        layout.setSpacing(LAYOUT.space20)
        layout.addLayout(self._make_header())
        layout.addWidget(self._filters)
        layout.addWidget(self._empty_state)
        layout.addWidget(self._result)
        layout.addStretch(1)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(DSScrollArea(content))

    def _setup_actions(self) -> None:
        self._but_search.set_action(self.search_requested.emit)
        self._but_send.set_action(self.send_requested.emit)

    def _make_header(self) -> QVBoxLayout:
        header = QVBoxLayout()
        header.setSpacing(LAYOUT.space4)
        header.addWidget(DSLabel(strings.DLG_META_TITULO, DSLabelStyle.title))
        header.addWidget(DSLabel(strings.META_SUBTITLE, DSLabelStyle.body_muted))
        return header

    ## MARK: - Private

    def _show_result(self, visible: bool) -> None:
        self._result.setVisible(visible)
        self._empty_state.setVisible(not visible)

    def _set_notice(self, notice: ConversionNoticeModel) -> None:
        status, icon = _STATUS[notice.level]
        self._notice.set_status(status)
        self._notice.set_image(DSImage.from_icon(icon))
        self._notice.set_text(notice.text)

    def _set_note(self, text: str | None) -> None:
        self._note.setText(text or "")
        self._note.setVisible(bool(text))

    def _set_details_visible(self, visible: bool) -> None:
        self._order_list.setVisible(visible)
        self._data_list.setVisible(visible)

    def _set_sending(self, sending: bool) -> None:
        self._number.set_enabled(not sending)
        self._but_search.update_state(
            DSButtonState.DISABLED if sending else DSButtonState.DEFAULT
        )

    @staticmethod
    def _detail_row(row: ConversionRowModel) -> DSDetailRow:
        status = None
        if row.ok is not None:
            status = DSStatusType.SUCCESS if row.ok else DSStatusType.ERROR
        if row.ok is False:
            style = DSLabelStyle.body_muted
        else:
            style = DSLabelStyle.mono_strong if row.mono else DSLabelStyle.body
        return DSDetailRow(row.label, row.value, status, style)

    ## MARK: - Public

    def get_number(self) -> str:
        return self._number.text

    def prepare_search(self) -> None:
        self._but_search.update_state(DSButtonState.LOADING)

    def prepare_send(self) -> None:
        self._set_sending(True)
        self._but_send.update_state(DSButtonState.LOADING)

    def show_placeholder(self) -> None:
        self._set_sending(False)
        self._show_result(False)

    def show_screen(self, screen: ConversionScreenModel) -> None:
        self._set_sending(False)
        self._set_notice(screen.notice)
        self._order_list.set_rows([self._detail_row(r) for r in screen.order_rows])
        self._data_list.set_rows([self._detail_row(r) for r in screen.data_rows])
        self._set_details_visible(True)
        self._set_note(screen.note)
        self._but_send.update_state(
            DSButtonState.DEFAULT if screen.can_send else DSButtonState.DISABLED
        )
        self._but_send.setText(strings.BTN_ENVIAR_META)
        self._footer.setVisible(True)
        self._show_result(True)

    def show_not_found(self, number: str) -> None:
        self._set_sending(False)
        self._set_notice(ConversionNoticeModel(
            NoticeLevel.ERROR, strings.META_NOT_FOUND.format(number=number)
        ))
        self._set_details_visible(False)
        self._set_note(None)
        self._but_send.update_state(DSButtonState.DISABLED)
        self._but_send.setText(strings.BTN_ENVIAR_META)
        self._footer.setVisible(True)
        self._show_result(True)

    def show_sent(self, date: str) -> None:
        self._set_sending(False)
        self._set_notice(ConversionNoticeModel(
            NoticeLevel.SUCCESS, strings.META_SENT.format(date=date)
        ))
        self._set_note(None)
        self._footer.setVisible(False)

    def show_send_failed(self, message: str) -> None:
        self._set_sending(False)
        self._set_notice(ConversionNoticeModel(NoticeLevel.ERROR, strings.META_SEND_FAILED))
        self._set_note(message)
        self._but_send.update_state(DSButtonState.DEFAULT)
        self._but_send.setText(strings.META_BTN_RETRY)
