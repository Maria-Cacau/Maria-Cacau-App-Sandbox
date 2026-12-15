"""Rodapé de atualização: um único widget na barra de status que troca de conteúdo conforme o estado."""

from dataclasses import replace

from mc_designsystem.components import (DSButton, DSButtonType, DSButtonWidth,
                                        DSIconLabel, DSImage, DSLabel,
                                        DSProgressBar)
from mc_designsystem.tokens import (LAYOUT, DSIcon, DSIconSize, DSLabelStyle,
                                    DSPalette, DSStatusType)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QWidget

from maria_cacau.assets import strings
from maria_cacau.core.helpers import format_size_progress
from maria_cacau.core.ids import UpdatesId

from ..domain.models import UpdateState, UpdateStatusModel
from ._labels import fitted_width

_ITEM_HEIGHT = 24
_CANCEL_SIZE = 20
_TEXT_WIDTH = 200  # pisos: crescem quando a fonte pede mais, para o texto nunca ser cortado
_BAR_WIDTH = 96
_PERCENT_WIDTH = 32
_BLOCK_GAP = LAYOUT.space8
_ICON_GAP = 6
_ERROR_GAP = LAYOUT.space8
_TRAILING_GAP = 2  # somado ao espaçamento da barra, dá 10 até a versão


def _warning_palette() -> DSPalette:
    """Cores do aviso amarelo: fundo e borda do status, sem mudar o tipo do botão."""
    status = DSStatusType.WARNING
    return replace(
        DSPalette(),
        surface_subtle=status.background,
        surface_hover=status.background,
        text=status.color,
        border=status.color,
    )


class UpdatesFooterView(QWidget):
    download_requested = pyqtSignal()
    install_requested  = pyqtSignal()
    cancel_requested   = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self._retry_state: UpdateState | None = None
        self._setup_ui()
        self.setVisible(False)

    ## MARK: - Life Cycle

    def _setup_ui(self) -> None:
        self._setup_components()
        self._setup_layout()
        self._setup_actions()

    def _setup_components(self) -> None:
        # Avisos clicáveis: versão disponível (baixar) e versão pronta (atualizar)
        palette = _warning_palette()
        self._but_download = DSButton(
            strings.UPDATES_FOOTER_AVAILABLE,
            DSButtonType.SECONDARY,
            DSButtonWidth.AUTO,
            image=DSImage.from_icon(DSIcon.INFO),
            palette=palette,
            height=_ITEM_HEIGHT,
            identifier=UpdatesId.FOOTER_DOWNLOAD,
        )
        self._but_install = DSButton(
            "",
            DSButtonType.SECONDARY,
            DSButtonWidth.AUTO,
            image=DSImage.from_icon(DSIcon.CHECK_CIRCLE),
            palette=palette,
            height=_ITEM_HEIGHT,
            identifier=UpdatesId.FOOTER_INSTALL,
        )

        # Download: texto com o tamanho, barra, porcentagem e o X de cancelar
        self._progress_text = DSLabel("", DSLabelStyle.caption)
        text_width = fitted_width(self._progress_text, self._widest_progress_text(), _TEXT_WIDTH)
        self._progress_text.setFixedWidth(text_width)
        self._progress_text.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._bar = DSProgressBar(0, shimmer=True, identifier=UpdatesId.FOOTER_PROGRESS)
        self._bar.setFixedWidth(_BAR_WIDTH)
        self._percent = DSLabel("", DSLabelStyle.caption_strong)
        percent_width = fitted_width(
            self._percent, strings.UPDATES_PERCENT.format(percent=100), _PERCENT_WIDTH
        )
        self._percent.setFixedWidth(percent_width)
        self._percent.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._but_cancel = DSButton(
            "",
            DSButtonType.ICON,
            image=DSImage.from_icon(DSIcon.CLOSE),
            height=_CANCEL_SIZE,
            identifier=UpdatesId.FOOTER_CANCEL,
        )
        self._download_block = QWidget()
        block_width = text_width + _BAR_WIDTH + percent_width + _CANCEL_SIZE + 3 * _BLOCK_GAP
        self._download_block.setFixedSize(block_width, _ITEM_HEIGHT)

        # Falha: ícone, mensagem e Tentar de novo
        error = DSStatusType.ERROR.color
        self._error_icon = DSIconLabel(DSIcon.X_CIRCLE, DSIconSize.SM, error)
        self._error_text = DSLabel("", DSLabelStyle.caption_medium)
        self._error_text.color = error
        self._error_text.set_palette(None)
        self._but_retry = DSButton(
            strings.UPDATES_BTN_RETRY,
            DSButtonType.DESTRUCTIVE,
            DSButtonWidth.AUTO,
            height=_ITEM_HEIGHT,
            identifier=UpdatesId.FOOTER_RETRY,
        )
        self._error_block = QWidget()

        # Botões nunca cortados na janela estreita
        self._keep_full_text(self._but_download)
        self._keep_full_text(self._but_retry)

    def _setup_layout(self) -> None:
        block = QHBoxLayout(self._download_block)
        block.setContentsMargins(0, 0, 0, 0)
        block.setSpacing(_BLOCK_GAP)
        block.addWidget(self._progress_text)
        block.addWidget(self._bar, 0, Qt.AlignmentFlag.AlignVCenter)
        block.addWidget(self._percent)
        block.addWidget(self._but_cancel, 0, Qt.AlignmentFlag.AlignVCenter)

        error = QHBoxLayout(self._error_block)
        error.setContentsMargins(0, 0, 0, 0)
        error.setSpacing(_ICON_GAP)
        error.addWidget(self._error_icon)
        error.addWidget(self._error_text)
        error.addSpacing(_ERROR_GAP - _ICON_GAP)
        error.addWidget(self._but_retry)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, _TRAILING_GAP, 0)
        root.setSpacing(0)
        for child in (self._but_download, self._but_install, self._download_block, self._error_block):
            root.addWidget(child, 0, Qt.AlignmentFlag.AlignVCenter)

    def _setup_actions(self) -> None:
        self._but_download.set_action(self.download_requested.emit)
        self._but_install.set_action(self.install_requested.emit)
        self._but_cancel.set_action(self.cancel_requested.emit)
        self._but_retry.set_action(self._emit_retry)

    ## MARK: - Private

    @staticmethod
    def _keep_full_text(button: DSButton) -> None:
        """Na janela estreita quem cede espaço é o texto da barra, não o botão."""
        button.setMinimumWidth(button.sizeHint().width())

    @staticmethod
    def _widest_progress_text() -> str:
        """Texto típico do pior caso de largura, para o bloco não mudar de tamanho durante o download."""
        progress = format_size_progress(612_000_000, 1_530_000_000)
        return strings.UPDATES_FOOTER_DOWNLOADING.format(version="0.0.0", progress=progress)

    def _emit_retry(self) -> None:
        if self._retry_state is UpdateState.INSTALL_FAILED:
            self.install_requested.emit()
        else:
            self.download_requested.emit()

    ## MARK: - Public

    def show_status(self, status: UpdateStatusModel) -> None:
        """Atualiza só o que mudou: o progresso mexe nos widgets existentes, não os recria."""
        state = status.state
        blocks = {
            self._but_download: state is UpdateState.AVAILABLE,
            self._but_install: state is UpdateState.READY,
            self._download_block: state is UpdateState.DOWNLOADING,
            self._error_block: status.failed,
        }
        # Esconde antes de mostrar: dois blocos visíveis ao mesmo tempo alargariam a janela.
        for block, visible in sorted(blocks.items(), key=lambda item: item[1]):
            block.setVisible(visible)
        self._retry_state = state if status.failed else None

        if state is UpdateState.READY:
            self._but_install.setText(strings.UPDATES_FOOTER_READY.format(version=status.release.version))
            self._keep_full_text(self._but_install)
        elif state is UpdateState.DOWNLOADING:
            release = status.release
            progress = format_size_progress(status.received, release.size)
            self._progress_text.setText(
                strings.UPDATES_FOOTER_DOWNLOADING.format(version=release.version, progress=progress)
            )
            self._bar.set_value(status.percent)
            self._percent.setText(strings.UPDATES_PERCENT.format(percent=status.percent))
        elif status.failed:
            text = state.failure_text
            self._error_text.setFixedWidth(fitted_width(self._error_text, text))
            self._error_text.setText(text)
        self.setVisible(status.footer_visible)
