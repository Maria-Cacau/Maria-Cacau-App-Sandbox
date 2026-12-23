"""Canal de comunicação entre o ViewModel (background thread) e o Controller (main thread)."""

from typing import Final

from PyQt6.QtCore import QObject, pyqtSignal


class MetaConversionSignals(QObject):
    connect_failed = pyqtSignal(object)  # ErrorModel
    order_loaded = pyqtSignal(object)   # ConversionScreenModel
    order_failed = pyqtSignal(object)   # ErrorModel
    sent         = pyqtSignal(str)      # data do envio
    send_failed  = pyqtSignal(object)   # ErrorModel


signals: Final = MetaConversionSignals()
