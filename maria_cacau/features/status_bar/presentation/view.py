from mc_designsystem.components import DSStatusBar
from mc_designsystem.tokens import DSStatusType
from PyQt6.QtCore import QTimer

from maria_cacau import __version__
from maria_cacau.assets import strings
from maria_cacau.core.ids import StatusBarId

from ..domain.state import StatusBarState


class StatusBarView(DSStatusBar):

    def __init__(self) -> None:
        super().__init__(trailing=f'v{__version__}', identifier=StatusBarId.ROOT)
        # Sem isto, o texto da planilha somado ao acessório viraria a largura mínima da janela; em tela
        # pequena o texto é que cede espaço.
        self.setMinimumWidth(1)

        self._base_text: str = ''
        self._base_state: StatusBarState = StatusBarState.NO_CREDENTIALS
        self._base_status: DSStatusType = DSStatusType.WARNING

        self.set_state(StatusBarState.NO_CREDENTIALS, strings.SB_SEM_CREDENCIAIS)

    def set_state(self, state: StatusBarState, text: str = '') -> None:
        if state.status is not None:
            self._base_state  = state
            self._base_status = state.status
        self._base_text = text
        self.set_text(text)
        self.set_status(self._base_status)
        self.set_blinking(state.blinking)

    def notify_done(self, msg: str) -> None:
        self.set_text(f'{msg}     {self._base_text}')
        QTimer.singleShot(3000, self._restore)

    def _restore(self) -> None:
        self.set_text(self._base_text)
        self.set_status(self._base_status)
        self.set_blinking(False)
