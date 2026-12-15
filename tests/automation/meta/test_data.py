"""Meta: os dados do pedido e os que vão para a Meta.

Cenários:
- MCBDD-71: pedido com todos os dados está pronto, com os dados certos e todos presentes;
- MCBDD-72: faltando e-mail, CEP, cidade ou sobrenome pode enviar, citando o que falta.
"""

import pytest

from maria_cacau.assets import strings
from tests.support.screens.meta import DataField, MetaScreen

from ._data import (COMPLETE_DATA, NUMBER_COMPLETE, NUMBER_PHONE_ONLY,
                    payment_label)


class TestMetaData:
    @pytest.mark.scenario("MCBDD-71")
    def test_complete_order_is_ready_with_all_data_present(self, meta: MetaScreen):
        # When
        meta.search(NUMBER_COMPLETE)

        # Then
        assert meta.notice == strings.META_READY
        assert meta.order == {
            strings.DLG_META_CAMPO_PEDIDO: NUMBER_COMPLETE,
            strings.DLG_META_CAMPO_CLIENTE: "Cliente Um",
            strings.DLG_META_CAMPO_VALOR: "R$ 25,00",
            strings.DLG_META_CAMPO_PAGAMENTO: payment_label(0),
        }
        assert meta.sent_data == COMPLETE_DATA
        assert meta.note is None
        assert meta.can_send

    @pytest.mark.scenario("MCBDD-72")
    def test_missing_data_can_send_and_names_what_is_missing(self, meta: MetaScreen):
        # When
        meta.search(NUMBER_PHONE_ONLY)

        # Then
        absent = strings.LBL_NAO_INFORMADO
        assert meta.notice == strings.META_READY_INCOMPLETE
        assert meta.sent_data == [
            COMPLETE_DATA[0],
            DataField(strings.DLG_META_CAMPO_EMAIL, absent, present=False),
            DataField(strings.DLG_META_CAMPO_NOME, strings.META_NO_LAST_NAME, present=False),
            DataField(strings.DLG_META_CAMPO_CEP, absent, present=False),
            DataField(strings.DLG_META_CAMPO_CIDADE, absent, present=False),
        ]
        assert meta.note == strings.META_MISSING_NOTE.format(
            missing="Sem e-mail, sem CEP, sem cidade e sem sobrenome"
        )
        assert meta.can_send
