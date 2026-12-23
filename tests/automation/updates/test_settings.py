"""Atualização: a seção de Configurações.

Cenários:
- MCBDD-100: verificar em Configurações, sem versão nova;
- MCBDD-101: verificar em Configurações, com versão nova;
- MCBDD-102: verificar fica bloqueado durante o download;
- MCBDD-110: formato da última verificação;
- MCBDD-113: Configurações acompanha a porcentagem do rodapé.
"""

from collections.abc import Callable
from datetime import datetime, timedelta

import pytest

from maria_cacau.assets import strings
from tests.support.guards import DialogAnswer
from tests.support.screens.updates import UpdatesScreen
from tests.support.updates import ReleaseSource

from ._given import VERSION, yesterday_evening


class TestUpdatesSettings:
    @pytest.mark.scenario("MCBDD-100")
    def test_check_without_new_version(
        self, updates: UpdatesScreen, release_source: ReleaseSource
    ):
        # Given
        release_source.publish("1.4.0")
        updates.save_last_check(yesterday_evening())
        release_source.go_offline()
        updates.reopen_app()
        release_source.go_online()
        release_source.hold_check()
        updates.open()
        assert updates.last_check == strings.UPDATES_YESTERDAY.format(time="18:10")

        # When
        updates.check()
        updates.wait_until(lambda: release_source.check_held)
        loading = updates.is_checking
        release_source.release_check()
        updates.wait_until(lambda: updates.notice == strings.UPDATES_NOTICE_UP_TO_DATE)

        # Then
        assert loading
        assert not updates.is_checking
        assert updates.can_check
        checked = updates.stored_last_check.astimezone()
        assert checked.date() == datetime.now().astimezone().date()
        assert updates.last_check == strings.UPDATES_TODAY.format(time=checked.strftime("%H:%M"))

    @pytest.mark.scenario("MCBDD-101")
    def test_check_with_new_version_then_download(
        self, updates: UpdatesScreen, release_source: ReleaseSource
    ):
        # Given
        release_source.publish(VERSION)
        release_source.pause_download_after(1)
        updates.open()

        # When
        updates.check()
        updates.wait_for_notice(
            strings.UPDATES_NOTICE_AVAILABLE.format(version=VERSION), strings.UPDATES_BTN_DOWNLOAD
        )
        updates.click_notice_action()
        updates.wait_until(lambda: release_source.is_paused)

        # Then
        assert release_source.downloads == 1
        assert updates.notice == strings.UPDATES_NOTICE_DOWNLOADING.format(version=VERSION)
        assert updates.footer_downloading

    @pytest.mark.scenario("MCBDD-102")
    def test_check_is_blocked_during_the_download(
        self, updates: UpdatesScreen, release_source: ReleaseSource, expected_dialog: Callable
    ):
        # Given
        release_source.publish(VERSION)
        release_source.pause_download_after(1)
        with expected_dialog(DialogAnswer.CONFIRM):
            updates.reopen_app()
        updates.wait_until(lambda: release_source.is_paused)

        # When
        updates.open()
        blocked = not updates.can_check
        updates.click_footer_cancel()
        release_source.resume()
        updates.wait_until(lambda: updates.can_check)

        # Then
        assert blocked
        assert updates.notice == strings.UPDATES_NOTICE_AVAILABLE.format(version=VERSION)

    @pytest.mark.scenario("MCBDD-110")
    def test_last_check_format(self, updates: UpdatesScreen, release_source: ReleaseSource):
        # Given
        now = datetime.now().astimezone()
        today = now.replace(hour=9, minute=42, second=0, microsecond=0)
        three_days_ago = (now - timedelta(days=3)).replace(hour=18, minute=10, second=0, microsecond=0)
        release_source.go_offline()
        shown = {}

        # When
        for name, moment in (
            ("today", today),
            ("yesterday", yesterday_evening()),
            ("three_days", three_days_ago),
            ("never", None),
        ):
            if moment is None:
                updates.forget_last_check()
            else:
                updates.save_last_check(moment)
            updates.reopen_app()
            updates.open()
            shown[name] = updates.last_check

        # Then
        assert shown == {
            "today": "Hoje, 09:42",
            "yesterday": "Ontem, 18:10",
            "three_days": three_days_ago.strftime("%d/%m/%Y, 18:10"),
            "never": "Nunca",
        }

    @pytest.mark.scenario("MCBDD-113")
    def test_settings_follows_the_footer_percentage(
        self, updates: UpdatesScreen, release_source: ReleaseSource, expected_dialog: Callable
    ):
        # Given
        release_source.publish(VERSION)
        release_source.pause_download_after(1)
        with expected_dialog(DialogAnswer.CONFIRM):
            updates.reopen_app()
        updates.wait_until(lambda: release_source.is_paused)
        updates.wait_until(lambda: updates.footer_percent > 0)

        # When
        updates.open()
        first = updates.footer_percent
        release_source.resume(pause_again_after=3)
        updates.wait_until(lambda: release_source.is_paused)
        updates.wait_until(lambda: updates.footer_percent > first)

        # Then
        assert first > 0
        assert updates.notice_percent == updates.footer_percent
        assert updates.notice == strings.UPDATES_NOTICE_DOWNLOADING.format(version=VERSION)
