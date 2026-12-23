"""Meta: a busca do pedido e o que ela decide sobre o envio.

Cenários:
- MCBDD-63: pedido já enviado mostra a data e não pode ser enviado de novo;
- MCBDD-64: o 7º dia depois do 1º pagamento ainda vale, o 8º não;
- MCBDD-65: pedido sem data do 1º pagamento não pode ser enviado;
- MCBDD-66: sem telefone e sem e-mail não pode; com um dos dois pode;
- MCBDD-75: pedido inexistente avisa na tela, com o número buscado;
- MCBDD-76: falha na busca com outro pedido na tela esvazia a tela;
- MCBDD-79: Enter no campo busca; campo vazio não faz nada.
"""

from collections.abc import Callable

import pytest
import requests

from maria_cacau.assets import strings
from tests.support.screens.meta import MetaScreen

from ._data import (
    NUMBER_COMPLETE,
    NUMBER_EMAIL_ONLY,
    NUMBER_EXPIRED,
    NUMBER_LAST_DAY,
    NUMBER_NO_CONTACT,
    NUMBER_NO_PAYMENT_DATE,
    NUMBER_PHONE_ONLY,
    NUMBER_SENT,
    SENT_AT,
    payment_label,
)

_MISSING_NUMBER = "99999,0"


class TestMetaQuery:
    @pytest.mark.scenario("MCBDD-63")
    def test_already_sent_order_shows_date_and_blocks_send(self, meta: MetaScreen):
        # When
        meta.search(NUMBER_SENT)

        # Then
        assert meta.notice == strings.META_ALREADY_SENT.format(date=SENT_AT)
        assert not meta.can_send

    @pytest.mark.scenario("MCBDD-64")
    def test_seventh_day_can_send_and_eighth_cannot(self, meta: MetaScreen):
        # When
        meta.search(NUMBER_LAST_DAY)

        # Then
        assert meta.notice == strings.META_READY
        assert meta.can_send

        # When
        meta.search(NUMBER_EXPIRED)

        # Then
        assert meta.notice == strings.META_OUTSIDE_WINDOW.format(date=payment_label(8), days=7)
        assert not meta.can_send

    @pytest.mark.scenario("MCBDD-65")
    def test_order_without_payment_date_cannot_be_sent(self, meta: MetaScreen):
        # When
        meta.search(NUMBER_NO_PAYMENT_DATE)

        # Then
        assert meta.notice == strings.META_NO_PAYMENT_DATE
        assert not meta.can_send

    @pytest.mark.scenario("MCBDD-66")
    def test_contact_needs_phone_or_email(self, meta: MetaScreen):
        # When
        meta.search(NUMBER_NO_CONTACT)

        # Then
        assert meta.notice == strings.META_NO_CONTACT
        assert not meta.can_send

        # When
        meta.search(NUMBER_PHONE_ONLY)

        # Then
        assert meta.can_send

        # When
        meta.search(NUMBER_EMAIL_ONLY)

        # Then
        assert meta.can_send

    @pytest.mark.scenario("MCBDD-75")
    def test_missing_order_shows_notice_with_number(self, meta: MetaScreen):
        # When
        meta.search_failing(_MISSING_NUMBER)

        # Then
        assert meta.notice == strings.META_NOT_FOUND.format(number=_MISSING_NUMBER)
        assert meta.sent_data == []
        assert not meta.can_send

    @pytest.mark.scenario("MCBDD-76")
    def test_failed_search_empties_the_screen(
        self, meta: MetaScreen, sheet_fault: Callable, expected_dialog: Callable
    ):
        # Given
        meta.search(NUMBER_COMPLETE)
        sheet_fault(requests.exceptions.ConnectionError())

        # When
        with expected_dialog() as dialog:
            meta.search_failing(NUMBER_LAST_DAY)

        # Then
        assert dialog.title == "Erro DS06"
        assert meta.is_empty
        assert not meta.can_send

    @pytest.mark.scenario("MCBDD-79")
    def test_enter_searches_and_empty_field_does_nothing(self, meta: MetaScreen):
        # Given
        meta.search_empty()
        meta.search_empty_with_enter()
        assert meta.is_empty

        # When
        meta.search_with_enter(NUMBER_COMPLETE)

        # Then
        assert meta.notice == strings.META_READY

        # When
        meta.search_empty()
        meta.search_empty_with_enter()

        # Then
        assert meta.notice == strings.META_READY
        assert meta.can_send
