from typing import Final

from PyQt6.QtCore import QObject, pyqtSignal


class UpdatesSignals(QObject):
    status_changed  = pyqtSignal(object)  # UpdateStatusModel
    found_on_launch = pyqtSignal(object)  # UpdateOfferModel — a verificação de abertura tem o que oferecer
    install_started = pyqtSignal()        # o instalador já está rodando: a tela fecha o app
    install_not_applied = pyqtSignal(object)  # ErrorModel — a abertura seguinte achou o app na versão anterior


signals: Final = UpdatesSignals()
