"""Estados de partida comuns dos testes de atualização, alcançados pelo caminho que o usuário faria."""

from collections.abc import Callable
from datetime import datetime, timedelta

from tests.support.guards import DialogAnswer
from tests.support.screens.updates import UpdatesScreen
from tests.support.updates import ReleaseSource

VERSION = "1.5.0"


def download_ready(
    updates: UpdatesScreen, source: ReleaseSource, expected_dialog: Callable, version: str = VERSION
) -> None:
    """A versão foi publicada, baixada pelo pop-up de abertura e espera no rodapé."""
    source.publish(version)
    with expected_dialog(DialogAnswer.CONFIRM):
        updates.reopen_app()
    updates.wait_until(lambda: updates.footer_offers_install)


def failed_twice(updates: UpdatesScreen, source: ReleaseSource, expected_dialog: Callable) -> None:
    """O download da versão nova falhou duas vezes: o aviso saiu do rodapé."""
    source.publish(VERSION)
    source.fail_download_after(1)
    with expected_dialog(DialogAnswer.CONFIRM):
        updates.reopen_app()
    updates.wait_until(lambda: updates.footer_shows_error)
    updates.click_footer_retry()
    updates.wait_until(lambda: not updates.footer_visible)
    assert source.downloads == 2


def yesterday_evening() -> datetime:
    return (datetime.now().astimezone() - timedelta(days=1)).replace(hour=18, minute=10, second=0, microsecond=0)
