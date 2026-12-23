"""Meta: falhas do envio.

Cenários:
- MCBDD-68: Meta fora do ar falha com o motivo e o pedido continua podendo ser enviado;
- MCBDD-69: tentar novamente depois de uma falha envia e mostra a data;
- MCBDD-70: Meta recusou o pedido: falha com o motivo e a busca não o mostra como já enviado;
- MCBDD-73: credenciais não configuradas ou expiradas falham, cada uma com o motivo;
- MCBDD-74: valor zerado deixa buscar, mas o envio é recusado com o motivo;
- MCBDD-77: buscar outro pedido depois de uma falha no envio não deixa sobra do anterior.
"""

from collections.abc import Callable

import pytest
import requests
from maria_cacau_backend.features.orders.subfeatures.conversion.errors import (
    MetaAuthError,
    MetaNotConfiguredError,
    MetaRejectedError,
    MetaUnavailableError,
    ZeroTotalError,
)
from maria_cacau_backend.testing import meta_error_response

from maria_cacau.assets import strings
from tests.support.screens.meta import MetaScreen

from ._data import (
    NUMBER_COMPLETE,
    NUMBER_LAST_DAY,
    NUMBER_ZERO_TOTAL,
    payment_label,
    sent_label,
)

_EXPIRED_TOKEN_CODE = 190
_INVALID_PARAMETER_CODE = 100


class TestMetaFailures:
    @pytest.mark.scenario("MCBDD-68")
    def test_meta_unavailable_fails_and_order_stays_sendable(
        self, meta: MetaScreen, meta_fault: Callable
    ):
        # Given
        meta.search(NUMBER_COMPLETE)
        meta_fault(requests.exceptions.ConnectionError())

        # When
        meta.send_failing()

        # Then
        assert meta.notice == strings.META_SEND_FAILED
        assert meta.note == MetaUnavailableError.user_message

        # When
        meta.search(NUMBER_COMPLETE)

        # Then
        assert meta.notice == strings.META_READY
        assert meta.can_send

    @pytest.mark.scenario("MCBDD-69")
    def test_retry_after_failure_sends(
        self, meta: MetaScreen, meta_fault: Callable, meta_events: Callable
    ):
        # Given
        meta.search(NUMBER_COMPLETE)
        meta_fault(meta_error_response(503, 2))
        meta.send_failing()
        assert meta.send_label == strings.META_BTN_RETRY

        # When
        meta.retry()

        # Then
        assert meta.notice == strings.META_SENT.format(date=sent_label())
        assert meta.send_label is None
        assert len(meta_events()) == 2

    @pytest.mark.scenario("MCBDD-70")
    def test_refused_order_fails_and_is_not_shown_as_sent(
        self, meta: MetaScreen, meta_fault: Callable
    ):
        # Given
        meta.search(NUMBER_COMPLETE)
        meta_fault(meta_error_response(400, _INVALID_PARAMETER_CODE))

        # When
        meta.send_failing()

        # Then
        assert meta.notice == strings.META_SEND_FAILED
        assert meta.note == MetaRejectedError.user_message

        # When
        meta.search(NUMBER_COMPLETE)

        # Then
        assert meta.notice == strings.META_REJECTED
        assert not meta.can_send

    @pytest.mark.scenario("MCBDD-73")
    def test_credentials_not_configured_or_expired_fail_with_their_reason(
        self, meta: MetaScreen, meta_fault: Callable
    ):
        # Given
        meta.search(NUMBER_COMPLETE)
        meta.remove_credentials()

        # When
        meta.send_failing()

        # Then
        assert meta.notice == strings.META_SEND_FAILED
        assert meta.note == MetaNotConfiguredError.user_message

        # Given
        meta.configure_credentials()
        meta_fault(meta_error_response(400, _EXPIRED_TOKEN_CODE))

        # When
        meta.retry_failing()

        # Then
        assert meta.notice == strings.META_SEND_FAILED
        assert meta.note == MetaAuthError.user_message

    @pytest.mark.scenario("MCBDD-74")
    def test_zero_total_can_be_searched_but_send_is_refused(
        self, meta: MetaScreen, meta_events: Callable
    ):
        # Given
        meta.search(NUMBER_ZERO_TOTAL)
        assert meta.can_send

        # When
        meta.send_failing()

        # Then
        assert meta.notice == strings.META_SEND_FAILED
        assert meta.note == ZeroTotalError.user_message
        assert meta_events() == []

    @pytest.mark.scenario("MCBDD-77")
    def test_search_after_failed_send_leaves_nothing_of_the_previous_order(
        self, meta: MetaScreen, meta_fault: Callable
    ):
        # Given
        meta.search(NUMBER_COMPLETE)
        meta_fault(requests.exceptions.ConnectionError())
        meta.send_failing()

        # When
        meta.search(NUMBER_LAST_DAY)

        # Then
        assert meta.notice == strings.META_READY
        assert meta.note is None
        assert meta.send_label == strings.BTN_ENVIAR_META
        assert meta.order[strings.DLG_META_CAMPO_PEDIDO] == NUMBER_LAST_DAY
        assert meta.order[strings.DLG_META_CAMPO_PAGAMENTO] == payment_label(7)
