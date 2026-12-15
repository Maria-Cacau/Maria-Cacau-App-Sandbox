from PyQt6.QtWidgets import QApplication, QMainWindow

from maria_cacau.assets import strings
from maria_cacau.features import HomeController


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()

        self._home = HomeController()

        self._setup_window()

    def _setup_window(self) -> None:
        screen = QApplication.primaryScreen().availableGeometry()
        self.setWindowTitle(strings.APP_TITLE)
        self.setMinimumSize(screen.width() - 300, screen.height() - 200)
        self.showMaximized()

        self.setCentralWidget(self._home.view)
