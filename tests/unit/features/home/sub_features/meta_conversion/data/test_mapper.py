"""`OrderMapper.from_response`: resposta do backend para o pedido da tela.

Cenários:
- pedido completo: cada campo no lugar certo;
- 1º pagamento: a parcela 1, mesmo fora da primeira posição; sem parcela 1, sem pagamentos ou com
  lista nula, a data fica `None`;
- telefone, e-mail, CEP e cidade vazios viram `None`; endereço ausente ou nulo, também;
- `meta` ausente ou nulo: sem status e sem data de envio; preenchido, passa como está.
"""

import pytest

from maria_cacau.features.home.sub_features.meta_conversion.data.mapper import (
    OrderMapper,
)
from tests.mocks.meta import http_response


def body(**sections: object) -> dict:
    base = {
        "number": "91001,0",
        "customer": {"name": "Cliente Um", "phone": "11 90000-0001", "email": "cliente@example.com"},
        "financial": {"total": 25.5, "payments": [{"installment": 1, "date": "13/12/2026"}]},
        "delivery": {"address": {"zip": "01310-100", "city": "São Paulo - SP"}},
        "meta": {"status": "Enviado", "sent_at": "13/12/26"},
    }
    return {**base, **sections}


class TestOrderMapper:
    def test_complete_order(self) -> None:
        """Cada campo da resposta chega ao campo certo do modelo."""
        # Given
        response = http_response(200, body())

        # When
        order = OrderMapper.from_response(response)

        # Then
        assert (order.number, order.customer_name, order.customer_phone, order.customer_email) == (
            "91001,0", "Cliente Um", "11 90000-0001", "cliente@example.com",
        )
        assert (order.total, order.first_payment_date) == (25.5, "13/12/2026")
        assert (order.zip_code, order.city) == ("01310-100", "São Paulo - SP")
        assert (order.meta_status, order.meta_sent_at) == ("Enviado", "13/12/26")

    def test_other_values_are_not_fixed(self) -> None:
        """Os mesmos campos com outros valores mudam o resultado."""
        # Given
        response = http_response(200, body(
            number="91002,1",
            customer={"name": "Outra Pessoa", "phone": "21 98888-7777", "email": "outra@example.com"},
            financial={"total": 80.0, "payments": [{"installment": 1, "date": "01/12/2026"}]},
            delivery={"address": {"zip": "20000-000", "city": "Rio de Janeiro - RJ"}},
            meta={"status": "Negado", "sent_at": None},
        ))

        # When
        order = OrderMapper.from_response(response)

        # Then
        assert (order.number, order.customer_name, order.customer_phone, order.customer_email) == (
            "91002,1", "Outra Pessoa", "21 98888-7777", "outra@example.com",
        )
        assert (order.total, order.first_payment_date) == (80.0, "01/12/2026")
        assert (order.zip_code, order.city) == ("20000-000", "Rio de Janeiro - RJ")
        assert (order.meta_status, order.meta_sent_at) == ("Negado", None)

    def test_first_payment_is_installment_one_wherever_it_is(self) -> None:
        """A data do 1º pagamento é a da parcela 1, não a da primeira da lista."""
        # Given
        payments = [
            {"installment": 2, "date": "20/12/2026"},
            {"installment": 1, "date": "13/12/2026"},
        ]
        response = http_response(200, body(financial={"total": 10.0, "payments": payments}))

        # When
        order = OrderMapper.from_response(response)

        # Then
        assert order.first_payment_date == "13/12/2026"

    @pytest.mark.parametrize("payments", [None, [], [{"installment": 2, "date": "20/12/2026"}]])
    def test_no_first_payment_gives_none(self, payments: list | None) -> None:
        """Sem parcela 1 não há data de pagamento."""
        # Given
        response = http_response(200, body(financial={"total": 10.0, "payments": payments}))

        # When
        order = OrderMapper.from_response(response)

        # Then
        assert order.first_payment_date is None

    def test_missing_payments_key_gives_none(self) -> None:
        """Resposta sem a chave de pagamentos também fica sem data."""
        # Given
        response = http_response(200, body(financial={"total": 10.0}))

        # When
        order = OrderMapper.from_response(response)

        # Then
        assert order.first_payment_date is None

    @pytest.mark.parametrize("empty", ["", None])
    def test_empty_contact_and_address_become_none(self, empty: str | None) -> None:
        """Texto vazio e nulo contam como dado ausente."""
        # Given
        response = http_response(200, body(
            customer={"name": "Cliente Um", "phone": empty, "email": empty},
            delivery={"address": {"zip": empty, "city": empty}},
        ))

        # When
        order = OrderMapper.from_response(response)

        # Then
        assert (order.customer_phone, order.customer_email, order.zip_code, order.city) == (None,) * 4

    def test_phone_alone_and_email_alone_are_kept(self) -> None:
        """Cada contato é lido sozinho, um não depende do outro."""
        # Given
        only_phone = http_response(200, body(customer={"name": "A B", "phone": "11 90000-0001"}))
        only_email = http_response(200, body(customer={"name": "A B", "email": "a@example.com"}))

        # When
        a = OrderMapper.from_response(only_phone)
        b = OrderMapper.from_response(only_email)

        # Then
        assert (a.customer_phone, a.customer_email) == ("11 90000-0001", None)
        assert (b.customer_phone, b.customer_email) == (None, "a@example.com")

    @pytest.mark.parametrize("delivery", [{}, {"address": None}, {"address": {}}])
    def test_missing_address_gives_none(self, delivery: dict) -> None:
        """Entrega sem endereço não derruba a leitura."""
        # Given
        response = http_response(200, body(delivery=delivery))

        # When
        order = OrderMapper.from_response(response)

        # Then
        assert (order.zip_code, order.city) == (None, None)

    @pytest.mark.parametrize("meta", [{}, None, "absent"])
    def test_missing_meta_gives_no_status(self, meta: dict | None | str) -> None:
        """Pedido que nunca passou pela Meta vem sem status e sem data de envio."""
        # Given
        payload = body()
        if meta == "absent":
            del payload["meta"]
        else:
            payload["meta"] = meta

        # When
        order = OrderMapper.from_response(http_response(200, payload))

        # Then
        assert (order.meta_status, order.meta_sent_at) == (None, None)
