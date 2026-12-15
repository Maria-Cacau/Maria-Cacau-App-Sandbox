from enum import Enum

from mc_designsystem.tokens import DSStatusType


class StatusBarState(Enum):
    NO_CREDENTIALS = 'no_credentials'
    NO_SHEET       = 'no_sheet'
    CONNECTED      = 'connected'
    BUSY           = 'busy'

    @property
    def status(self) -> DSStatusType | None:
        """Status do DS do estado; `None` em BUSY, que mantém o status do estado base."""
        match self:
            case StatusBarState.NO_CREDENTIALS | StatusBarState.NO_SHEET:
                return DSStatusType.WARNING
            case StatusBarState.CONNECTED:
                return DSStatusType.SUCCESS
            case StatusBarState.BUSY:
                return None

    @property
    def blinking(self) -> bool:
        return self is StatusBarState.BUSY
