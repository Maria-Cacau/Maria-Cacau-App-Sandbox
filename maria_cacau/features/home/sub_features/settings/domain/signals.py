"""Canal de comunicação entre o ViewModel (background thread) e o Controller (main thread)."""

from typing import Final

from PyQt6.QtCore import QObject, pyqtSignal


class SettingsSignals(QObject):
    screen_loaded = pyqtSignal(object)  # SettingsScreenModel
    screen_failed = pyqtSignal(object)  # ErrorModel


signals: Final = SettingsSignals()
