"""Entry point da aplicação. Execute com: python -m maria_cacau"""

import sys

from PyQt6.QtWidgets import QApplication

from maria_cacau import __app_name__
from maria_cacau.app import AppCoordinator, exception_hook


def main():
    if sys.platform == 'win32':
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('com.mariacacau.app')
        # O instalador espera o app fechar por este mutex; o Windows o libera quando o processo
        # termina, por isso o handle nunca é fechado.
        ctypes.windll.kernel32.CreateMutexW(None, False, f'{__app_name__}Mutex')

    app = QApplication(sys.argv)

    exception_hook.install()
    coordinator = AppCoordinator(app)
    coordinator.launch()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
