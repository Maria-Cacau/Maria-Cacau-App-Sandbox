"""Atualização: o que o app faz ao abrir.

Cenários:
- MCBDD-87: versão nova ao abrir mostra o pop-up;
- MCBDD-95: versão de desenvolvimento nunca se atualiza;
- MCBDD-99: já na versão mais recente, nada aparece ao abrir;
- MCBDD-106: saiu uma versão mais nova que a já baixada.
"""

from collections.abc import Callable

import pytest

from maria_cacau.assets import strings
from maria_cacau.core.helpers import format_datetime
from maria_cacau.core.ids import UpdatesId
from tests.support.screens.updates import UpdatesScreen
from tests.support.updates import DEVELOPMENT, ReleaseSource

from ._given import VERSION, download_ready


class TestUpdatesOpen:
    @pytest.mark.scenario("MCBDD-87")
    def test_new_version_on_open_shows_popup(
        self, updates: UpdatesScreen, release_source: ReleaseSource, expected_dialog: Callable
    ):
        # Given
        release_source.publish(VERSION)
        assert updates.downloaded_files == []

        # When
        with expected_dialog() as dialog:
            updates.reopen_app()

        # Then
        assert dialog.identifier == UpdatesId.DIALOG_AVAILABLE
        assert dialog.title == strings.UPDATES_DLG_AVAILABLE_TITLE
        assert dialog.message == strings.UPDATES_DLG_AVAILABLE_MSG.format(new=VERSION, current="1.4.0")
        assert dialog.buttons == (strings.UPDATES_BTN_DOWNLOAD, strings.UPDATES_DLG_LATER)

    @pytest.mark.scenario("MCBDD-95")
    def test_development_build_never_updates(
        self, updates: UpdatesScreen, release_source: ReleaseSource
    ):
        # Given
        updates.use_build(DEVELOPMENT)
        release_source.publish(VERSION)

        # When
        updates.reopen_app()
        updates.open()

        # Then
        assert release_source.checks == 0
        assert not updates.footer_visible
        assert updates.details == {
            strings.UPDATES_ROW_VERSION: DEVELOPMENT.version,
            strings.UPDATES_ROW_CHANNEL: strings.UPDATES_CHANNEL_DEV,
            strings.UPDATES_ROW_BRANCH: DEVELOPMENT.branch,
            strings.UPDATES_ROW_COMMIT: DEVELOPMENT.commit,
            strings.UPDATES_ROW_BUILT_AT: format_datetime(DEVELOPMENT.built_at),
        }
        assert not updates.can_check
        assert updates.dev_note_visible
        assert updates.notice is None

    @pytest.mark.scenario("MCBDD-99")
    def test_already_latest_version_shows_nothing_on_open(
        self, updates: UpdatesScreen, release_source: ReleaseSource
    ):
        # Given
        release_source.publish("1.4.0")

        # When
        updates.reopen_app()

        # Then
        assert release_source.checks == 1
        assert not updates.footer_visible
        assert updates.downloaded_files == []

    @pytest.mark.scenario("MCBDD-106")
    def test_newer_version_than_the_downloaded_one_is_offered_instead(
        self, updates: UpdatesScreen, release_source: ReleaseSource, expected_dialog: Callable
    ):
        # Given
        download_ready(updates, release_source, expected_dialog)
        release_source.publish("1.6.0")

        # When
        with expected_dialog() as dialog:
            updates.reopen_app()

        # Then
        assert dialog.identifier == UpdatesId.DIALOG_AVAILABLE
        assert dialog.message == strings.UPDATES_DLG_AVAILABLE_MSG.format(new="1.6.0", current="1.4.0")
        assert updates.footer_offers_download
        assert not updates.footer_offers_install
