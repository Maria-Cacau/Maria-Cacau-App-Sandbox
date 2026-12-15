"""Erros da feature de atualização."""

from maria_cacau.assets import strings
from maria_cacau.core.environment import DATA_DIR
from maria_cacau.core.error import ErrorModel

from ..constants import INSTALL_LOG_NAME


class UpdateError(Exception):
    """Falha ao verificar, baixar ou instalar uma atualização."""


class UpdateVerificationError(UpdateError):
    """O arquivo baixado não é o que o manifesto promete (tamanho, hash ou conteúdo do zip)."""


class UpdateCancelledError(UpdateError):
    """O download foi interrompido pelo usuário ou pelo fechamento do app."""


class InstallNotAppliedError(ErrorModel):
    """O instalador foi aberto, mas na abertura seguinte o app ainda está na versão anterior."""

    def __init__(self, version: str) -> None:
        super().__init__(
            code="UPD001",
            user_message=strings.UPDATES_INSTALL_NOT_APPLIED.format(path=DATA_DIR / INSTALL_LOG_NAME),
            dev_message=f"App ainda na versão {version} após abrir o instalador.",
        )
