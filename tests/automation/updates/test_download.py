"""Atualização: o download pelo pop-up e pelo rodapé.

Cenários:
- MCBDD-88: baixar não trava o trabalho;
- MCBDD-96: Depois leva o aviso para o rodapé;
- MCBDD-97: cancelar o download;
- MCBDD-98: fechar no meio do download começa do zero;
- MCBDD-111: clique duplo em baixar abre um download só.
"""

from collections.abc import Callable
from datetime import date

import pytest

from maria_cacau.assets import strings
from maria_cacau.core.ids import UpdatesId
from tests.support.guards import DialogAnswer
from tests.support.screens.deliveries import DeliveriesScreen
from tests.support.screens.products import ProductsScreen
from tests.support.screens.updates import UpdatesScreen
from tests.support.updates import QueryGate, ReleaseSource

from ._given import VERSION

_WEEK = (date(2026, 12, 7), date(2026, 12, 13))
_FIRST_PROGRESS = strings.UPDATES_FOOTER_DOWNLOADING.format(version=VERSION, progress="0,5 de 2,0 MB")
_THIRD_PROGRESS = strings.UPDATES_FOOTER_DOWNLOADING.format(version=VERSION, progress="1,5 de 2,0 MB")


class TestUpdatesDownload:
    @pytest.mark.scenario("MCBDD-88")
    def test_download_does_not_block_the_work(
        self,
        updates: UpdatesScreen,
        products: ProductsScreen,
        deliveries: DeliveriesScreen,
        release_source: ReleaseSource,
        busy_query: QueryGate,
        expected_dialog: Callable,
    ):
        # Given
        release_source.publish(VERSION)
        release_source.pause_download_after(1)
        products.open()
        products.set_period(*_WEEK)
        query = products.begin_query()
        updates.wait_until(busy_query.entered.is_set)

        # When
        with expected_dialog(DialogAnswer.CONFIRM):
            updates.reopen_app()
        updates.wait_until(lambda: release_source.is_paused)
        updates.wait_until(lambda: updates.footer_percent > 0)
        deliveries.open()
        release_source.resume(pause_again_after=3)
        updates.wait_until(lambda: release_source.is_paused)
        updates.wait_until(lambda: updates.footer_progress_text == _THIRD_PROGRESS)

        # Then
        assert updates.footer_downloading
        assert updates.footer_bar == updates.footer_percent
        assert deliveries.is_empty
        busy_query.release()
        products.finish_query(query)
        assert products.quantities
        release_source.resume()
        updates.wait_until(lambda: updates.footer_offers_install)

    @pytest.mark.scenario("MCBDD-96")
    def test_later_moves_the_notice_to_the_footer(
        self, updates: UpdatesScreen, release_source: ReleaseSource, expected_dialog: Callable
    ):
        # Given
        release_source.publish(VERSION)
        release_source.pause_download_after(1)
        with expected_dialog(DialogAnswer.CANCEL) as dialog:
            updates.reopen_app()
        assert dialog.identifier == UpdatesId.DIALOG_AVAILABLE
        assert release_source.downloads == 0

        # When
        assert updates.footer_offers_download
        assert updates.footer_download_text == strings.UPDATES_FOOTER_AVAILABLE
        updates.click_footer_download()
        updates.wait_until(lambda: release_source.is_paused)

        # Then
        assert release_source.downloads == 1
        assert updates.footer_downloading
        assert not updates.footer_offers_download

    @pytest.mark.scenario("MCBDD-97")
    def test_cancel_the_download_goes_back_to_the_available_notice(
        self, updates: UpdatesScreen, release_source: ReleaseSource, expected_dialog: Callable
    ):
        # Given
        release_source.publish(VERSION)
        release_source.pause_download_after(1)
        with expected_dialog(DialogAnswer.CONFIRM):
            updates.reopen_app()
        updates.wait_until(lambda: release_source.is_paused)
        assert updates.footer_downloading

        # When
        updates.click_footer_cancel()
        release_source.resume()
        updates.wait_until(lambda: updates.footer_offers_download)

        # Then
        assert updates.footer_download_text == strings.UPDATES_FOOTER_AVAILABLE
        assert not updates.footer_downloading
        assert not updates.footer_offers_install
        assert not updates.footer_shows_error
        assert updates.downloaded_files == []

    @pytest.mark.scenario("MCBDD-98")
    def test_closing_mid_download_restarts_from_zero(
        self, updates: UpdatesScreen, release_source: ReleaseSource, expected_dialog: Callable
    ):
        # Given
        release_source.publish(VERSION)
        release_source.pause_download_after(1)
        with expected_dialog(DialogAnswer.CONFIRM):
            updates.reopen_app()
        updates.wait_until(lambda: release_source.is_paused)
        updates.wait_until(lambda: updates.footer_percent > 0)
        assert updates.footer_progress_text == _FIRST_PROGRESS
        updates.close_app()
        release_source.resume()
        updates.wait_worker()
        assert updates.downloaded_files == []

        # When
        release_source.pause_download_after(1)
        with expected_dialog(DialogAnswer.CONFIRM) as dialog:
            updates.reopen_app()
        updates.wait_until(lambda: release_source.is_paused)

        # Then
        assert dialog.identifier == UpdatesId.DIALOG_AVAILABLE
        assert release_source.downloads == 2
        updates.wait_until(lambda: updates.footer_percent > 0)
        assert updates.footer_progress_text == _FIRST_PROGRESS

    @pytest.mark.scenario("MCBDD-111")
    def test_double_click_on_download_starts_only_one(
        self, updates: UpdatesScreen, release_source: ReleaseSource, expected_dialog: Callable
    ):
        # Given
        release_source.publish(VERSION)
        release_source.pause_download_after(1)
        with expected_dialog(DialogAnswer.CANCEL):
            updates.reopen_app()
        assert updates.footer_offers_download

        # When
        updates.double_click_footer_download()
        updates.wait_until(lambda: release_source.is_paused)
        release_source.resume()
        updates.wait_until(lambda: updates.footer_offers_install)

        # Then
        assert release_source.downloads == 1
