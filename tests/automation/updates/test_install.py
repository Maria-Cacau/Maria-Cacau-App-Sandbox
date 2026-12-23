"""Atualização: instalar a versão pronta.

Cenários:
- MCBDD-89: atualizar pela versão pronta no rodapé;
- MCBDD-92: versão já baixada instala sem baixar de novo;
- MCBDD-93: versão já baixada instala mesmo sem internet;
- MCBDD-108: atualizar espera o que está em andamento;
- MCBDD-109: cancelar a espera volta para a versão pronta;
- MCBDD-112: clique duplo em atualizar abre uma instalação só;
- MCBDD-114: Depois no pop-up de versão pronta.
"""

from collections.abc import Callable
from datetime import date

import pytest

from maria_cacau.assets import strings
from maria_cacau.core.ids import UpdatesId
from tests.support.guards import DialogAnswer
from tests.support.screens.products import ProductsScreen
from tests.support.screens.updates import UpdatesScreen
from tests.support.updates import Installer, Launch, QueryGate, ReleaseSource

from ._given import VERSION, download_ready

_WEEK = (date(2026, 12, 7), date(2026, 12, 13))
_INSTALLED = [Launch("setup.exe", VERSION)]
_READY_TEXT = strings.UPDATES_FOOTER_READY.format(version=VERSION)


class TestUpdatesInstall:
    @pytest.mark.scenario("MCBDD-89")
    def test_install_from_the_footer_without_confirmation(
        self,
        updates: UpdatesScreen,
        release_source: ReleaseSource,
        installer: Installer,
        expected_dialog: Callable,
    ):
        # Given
        download_ready(updates, release_source, expected_dialog)
        assert updates.footer_install_text == _READY_TEXT

        # When
        updates.click_footer_install()
        updates.wait_until(lambda: updates.installing_dialog_open)
        updates.wait_until(lambda: installer.launches)

        # Then
        assert updates.installing_dialog_title == strings.UPDATES_DLG_INSTALLING_TITLE
        assert installer.launches == _INSTALLED
        updates.wait_until(lambda: installer.quits == 1)

    @pytest.mark.scenario("MCBDD-92")
    def test_downloaded_version_installs_without_downloading_again(
        self,
        updates: UpdatesScreen,
        release_source: ReleaseSource,
        installer: Installer,
        expected_dialog: Callable,
    ):
        # Given
        download_ready(updates, release_source, expected_dialog)
        assert release_source.downloads == 1

        # When
        with expected_dialog(DialogAnswer.CONFIRM) as dialog:
            updates.reopen_app()
        updates.wait_until(lambda: installer.launches)

        # Then
        assert dialog.identifier == UpdatesId.DIALOG_READY
        assert dialog.title == strings.UPDATES_DLG_READY_TITLE
        assert dialog.message == strings.UPDATES_DLG_READY_MSG.format(new=VERSION, current="1.4.0")
        assert dialog.buttons == (strings.UPDATES_BTN_INSTALL, strings.UPDATES_DLG_LATER)
        assert installer.launches == _INSTALLED
        assert release_source.downloads == 1

    @pytest.mark.scenario("MCBDD-93")
    def test_downloaded_version_installs_even_without_internet(
        self,
        updates: UpdatesScreen,
        release_source: ReleaseSource,
        installer: Installer,
        expected_dialog: Callable,
    ):
        # Given
        download_ready(updates, release_source, expected_dialog)
        release_source.go_offline()

        # When
        with expected_dialog(DialogAnswer.CONFIRM) as dialog:
            updates.reopen_app()
        updates.wait_until(lambda: installer.launches)

        # Then
        assert dialog.identifier == UpdatesId.DIALOG_READY
        assert installer.launches == _INSTALLED
        assert not updates.footer_shows_error

    @pytest.mark.scenario("MCBDD-108")
    def test_update_waits_for_the_work_in_progress(
        self,
        updates: UpdatesScreen,
        products: ProductsScreen,
        release_source: ReleaseSource,
        installer: Installer,
        busy_query: QueryGate,
        expected_dialog: Callable,
    ):
        # Given
        download_ready(updates, release_source, expected_dialog)
        products.open()
        products.set_period(*_WEEK)
        query = products.begin_query()
        updates.wait_until(busy_query.entered.is_set)

        # When
        updates.click_footer_install()
        updates.wait_until(lambda: updates.waiting_dialog_open)

        # Then
        assert updates.waiting_dialog_title == strings.UPDATES_DLG_WAITING_TITLE
        assert installer.launches == []
        busy_query.release()
        products.finish_query(query)
        updates.wait_until(lambda: installer.launches)
        assert installer.launches == _INSTALLED
        assert not updates.waiting_dialog_open

    @pytest.mark.scenario("MCBDD-109")
    def test_cancel_the_wait_goes_back_to_the_ready_version(
        self,
        updates: UpdatesScreen,
        products: ProductsScreen,
        release_source: ReleaseSource,
        installer: Installer,
        busy_query: QueryGate,
        expected_dialog: Callable,
    ):
        # Given
        download_ready(updates, release_source, expected_dialog)
        products.open()
        products.set_period(*_WEEK)
        query = products.begin_query()
        updates.wait_until(busy_query.entered.is_set)
        updates.click_footer_install()
        updates.wait_until(lambda: updates.waiting_dialog_open)

        # When
        updates.cancel_waiting()
        busy_query.release()
        products.finish_query(query)
        updates.wait_for_absence()

        # Then
        assert not updates.waiting_dialog_open
        assert not updates.installing_dialog_open
        assert installer.launches == []
        assert updates.footer_install_text == _READY_TEXT

    @pytest.mark.scenario("MCBDD-112")
    def test_double_click_on_update_starts_only_one_installation(
        self,
        updates: UpdatesScreen,
        release_source: ReleaseSource,
        installer: Installer,
        expected_dialog: Callable,
    ):
        # Given
        download_ready(updates, release_source, expected_dialog)

        # When
        updates.double_click_footer_install()
        updates.wait_until(lambda: installer.quits == 1)
        updates.wait_worker()

        # Then
        assert installer.launches == _INSTALLED

    @pytest.mark.scenario("MCBDD-114")
    def test_later_on_the_ready_popup_keeps_the_version_in_the_footer(
        self,
        updates: UpdatesScreen,
        release_source: ReleaseSource,
        installer: Installer,
        expected_dialog: Callable,
    ):
        # Given
        download_ready(updates, release_source, expected_dialog)

        # When
        with expected_dialog(DialogAnswer.CANCEL) as dialog:
            updates.reopen_app()

        # Then
        assert dialog.identifier == UpdatesId.DIALOG_READY
        assert installer.launches == []
        assert updates.footer_install_text == _READY_TEXT
