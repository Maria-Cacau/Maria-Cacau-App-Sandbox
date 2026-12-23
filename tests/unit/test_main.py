"""`maria_cacau/__main__.py`: o nome do app e o mutex que o instalador espera.

Cenários:
- o nome do app e o nome do mutex criado no Windows são exatamente os que o instalador procura;
- fora do Windows nenhum mutex é criado.

Fora deste arquivo: a janela e o ciclo de vida do app (app/test_coordinator).
"""

import sys
import types
from unittest.mock import MagicMock

import pytest

from maria_cacau import __app_name__
from maria_cacau import __main__ as entry_point

_NAME_MESSAGE = (
    'O nome do app mudou. O instalador procura o mutex "<nome>Mutex" para esperar o app fechar: com outro '
    'nome ele não percebe que o app está aberto e instala por cima dele.'
)
_MUTEX_MESSAGE = (
    'O nome do mutex mudou. O instalador espera o app fechar por "MC ConsultasMutex": com outro nome ele '
    'não percebe que o app está aberto.'
)


@pytest.fixture
def launched(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Troca o Qt e o coordenador por dublês: `main()` só chega até o `exit`."""
    monkeypatch.setattr(entry_point, 'QApplication', MagicMock())
    monkeypatch.setattr(entry_point, 'AppCoordinator', MagicMock())
    monkeypatch.setattr(entry_point.sys, 'exit', MagicMock())
    return entry_point.AppCoordinator


def test_app_name_is_the_one_the_installer_knows() -> None:
    """O instalador monta o nome do mutex a partir deste texto."""
    # When / Then
    assert __app_name__ == 'MC Consultas', _NAME_MESSAGE


def test_windows_creates_the_mutex_the_installer_waits_on(
    monkeypatch: pytest.MonkeyPatch, launched: MagicMock,
) -> None:
    """O instalador só segue quando o Windows libera este mutex, ao fechar o processo."""
    # Given
    ctypes = MagicMock()
    monkeypatch.setitem(sys.modules, 'ctypes', ctypes)
    monkeypatch.setattr(entry_point.sys, 'platform', 'win32')

    # When
    entry_point.main()

    # Then
    created = [call.args for call in ctypes.windll.kernel32.CreateMutexW.call_args_list]
    assert created == [(None, False, 'MC ConsultasMutex')], _MUTEX_MESSAGE
    launched.return_value.launch.assert_called_once()


def test_other_platforms_create_no_mutex(monkeypatch: pytest.MonkeyPatch, launched: MagicMock) -> None:
    """Só o instalador do Windows usa o mutex."""
    # Given
    ctypes = types.SimpleNamespace(windll=MagicMock())
    monkeypatch.setitem(sys.modules, 'ctypes', ctypes)
    monkeypatch.setattr(entry_point.sys, 'platform', 'darwin')

    # When
    entry_point.main()

    # Then
    ctypes.windll.kernel32.CreateMutexW.assert_not_called()
