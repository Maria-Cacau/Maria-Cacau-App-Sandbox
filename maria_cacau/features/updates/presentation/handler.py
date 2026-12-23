"""Ponte entre o app e a feature Atualizações: fora da feature, toda chamada passa por aqui."""

from mc_designsystem.components import DSStatusBar

from .controller import UpdatesController


class UpdatesHandler:
    def __init__(self) -> None:
        self._controller = UpdatesController()

    def connect_status_bar(self, status_bar: DSStatusBar) -> None:
        """A partir daqui a barra acompanha a atualização sozinha: aviso, progresso e falha."""
        status_bar.set_accessory(self._controller.footer)

    def check_update_available(self) -> None:
        """Procura versão nova; se houver, a própria feature avisa o usuário."""
        self._controller.check()
