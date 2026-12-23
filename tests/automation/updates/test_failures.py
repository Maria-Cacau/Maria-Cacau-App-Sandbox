"""Atualização: falhas ao verificar e ao baixar.

Cenários:
- MCBDD-90: falha de download não quebra o app;
- MCBDD-91: arquivo que não confere nunca é instalado;
- MCBDD-94: sem internet não avisa nada;
- MCBDD-103: a segunda falha sai do rodapé;
- MCBDD-104: depois de duas falhas, só Configurações insiste;
- MCBDD-105: download que dá certo depois das falhas volta ao rodapé;
- MCBDD-107: reabrir o app devolve as duas tentativas.
"""

from collections.abc import Callable
from datetime import date

import pytest

from maria_cacau.assets import strings
from maria_cacau.core.ids import UpdatesId
from tests.support.guards import DialogAnswer
from tests.support.screens.products import ProductsScreen
from tests.support.screens.updates import UpdatesScreen
from tests.support.updates import Installer, ReleaseSource

from ._given import VERSION, failed_twice, yesterday_evening

_WEEK = (date(2026, 12, 7), date(2026, 12, 13))


class TestUpdatesFailures:
    @pytest.mark.scenario("MCBDD-90")
    def test_download_failure_does_not_break_the_app(
        self,
        updates: UpdatesScreen,
        products: ProductsScreen,
        release_source: ReleaseSource,
        installer: Installer,
        expected_dialog: Callable,
    ):
        # Given
        release_source.publish(VERSION)
        release_source.pause_download_after(1)
        release_source.fail_download_after(2)
        with expected_dialog(DialogAnswer.CONFIRM):
            updates.reopen_app()
        updates.wait_until(lambda: release_source.is_paused)
        assert updates.footer_downloading

        # When
        release_source.resume()
        updates.wait_until(lambda: updates.footer_shows_error)

        # Then
        assert updates.footer_error_text == strings.UPDATES_FAILED_DOWNLOAD
        assert not updates.footer_downloading
        assert not updates.footer_offers_install
        assert updates.downloaded_files == []
        assert installer.launches == []
        products.open()
        products.set_period(*_WEEK)
        products.query()
        assert products.quantities

    @pytest.mark.scenario("MCBDD-91")
    def test_file_that_does_not_match_is_never_installed(
        self,
        updates: UpdatesScreen,
        release_source: ReleaseSource,
        installer: Installer,
        expected_dialog: Callable,
    ):
        # Given
        release_source.publish(VERSION)
        release_source.tamper()

        # When
        with expected_dialog(DialogAnswer.CONFIRM):
            updates.reopen_app()
        updates.wait_until(lambda: updates.footer_shows_error)

        # Then
        assert updates.footer_error_text == strings.UPDATES_FAILED_VERIFY
        assert not updates.footer_offers_install
        assert updates.downloaded_files == []
        assert installer.launches == []

    @pytest.mark.scenario("MCBDD-94")
    def test_offline_shows_no_warning(
        self, updates: UpdatesScreen, release_source: ReleaseSource
    ):
        # Given
        updates.save_last_check(yesterday_evening())
        release_source.publish(VERSION)
        release_source.go_offline()

        # When
        updates.reopen_app()
        updates.open()
        before = updates.last_check
        updates.check()
        updates.wait_worker()

        # Then
        assert before == strings.UPDATES_YESTERDAY.format(time="18:10")
        assert not updates.footer_visible
        assert updates.notice is None
        assert updates.can_check
        assert updates.last_check == before
        assert updates.stored_last_check == yesterday_evening()

    @pytest.mark.scenario("MCBDD-103")
    def test_second_failure_leaves_the_footer(
        self, updates: UpdatesScreen, release_source: ReleaseSource, expected_dialog: Callable
    ):
        # Given
        release_source.publish(VERSION)
        release_source.fail_download_after(1)
        with expected_dialog(DialogAnswer.CONFIRM):
            updates.reopen_app()
        updates.wait_until(lambda: updates.footer_shows_error)

        # When
        updates.click_footer_retry()
        updates.wait_until(lambda: not updates.footer_visible)
        updates.open()

        # Then
        assert release_source.downloads == 2
        updates.wait_for_notice(strings.UPDATES_FAILED_DOWNLOAD, strings.UPDATES_BTN_RETRY)

    @pytest.mark.scenario("MCBDD-104")
    def test_after_two_failures_only_settings_insists(
        self, updates: UpdatesScreen, release_source: ReleaseSource, expected_dialog: Callable
    ):
        # Given
        failed_twice(updates, release_source, expected_dialog)
        updates.open()

        # When
        updates.click_notice_action()
        updates.wait_until(lambda: release_source.downloads == 3)
        updates.wait_for_notice(strings.UPDATES_FAILED_DOWNLOAD, strings.UPDATES_BTN_RETRY)
        updates.check()

        # Then
        updates.wait_for_notice(
            strings.UPDATES_NOTICE_AVAILABLE.format(version=VERSION), strings.UPDATES_BTN_DOWNLOAD
        )
        assert not updates.footer_visible
        updates.click_notice_action()
        updates.wait_until(lambda: release_source.downloads == 4)
        updates.wait_for_notice(strings.UPDATES_FAILED_DOWNLOAD, strings.UPDATES_BTN_RETRY)
        assert not updates.footer_visible

    @pytest.mark.scenario("MCBDD-105")
    def test_successful_download_after_failures_returns_to_the_footer(
        self, updates: UpdatesScreen, release_source: ReleaseSource, expected_dialog: Callable
    ):
        # Given
        failed_twice(updates, release_source, expected_dialog)
        updates.open()
        release_source.fail_download_after(None)

        # When
        updates.click_notice_action()
        updates.wait_until(lambda: updates.footer_offers_install)

        # Then
        assert updates.footer_install_text == strings.UPDATES_FOOTER_READY.format(version=VERSION)

    @pytest.mark.scenario("MCBDD-107")
    def test_reopening_the_app_gives_back_the_two_attempts(
        self, updates: UpdatesScreen, release_source: ReleaseSource, expected_dialog: Callable
    ):
        # Given
        failed_twice(updates, release_source, expected_dialog)
        assert not updates.footer_visible

        # When
        with expected_dialog(DialogAnswer.CONFIRM) as dialog:
            updates.reopen_app()
        updates.wait_until(lambda: updates.footer_shows_error)

        # Then
        assert dialog.identifier == UpdatesId.DIALOG_AVAILABLE
        assert updates.footer_error_text == strings.UPDATES_FAILED_DOWNLOAD
