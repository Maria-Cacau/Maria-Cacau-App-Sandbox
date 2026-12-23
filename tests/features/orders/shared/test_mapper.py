"""`OrderMapper.to_model`: linha da planilha vira o pedido do backend.

Cenários:
- produtos: nome sem espaços nas pontas, "-" e vazio ignorados, quantidade/preço/total convertidos;
- campo "Outro Espec." ("quantidade nome" separados por //): soma ao produto de mesmo nome sem diferenciar
  maiúsculas, cria produto novo, junta repetidos, ignora item fora do formato registrando só a contagem
  dos ignorados no log (nunca o texto);
- valores financeiros: subtotal pela soma dos totais, retira, parcelas (valor zero ignorado, número da
  parcela, confirmação em várias grafias);
- opcionais que viram `None` quando vazios (e-mail, complemento, observações, meta, código do Tiny);
- endereço só quando há rua ou CEP; evento só quando há tipo diferente de "-";
- comprador (nome, parentesco, telefone, CPF, e-mail) e presenteado (nome, sexo, evento).

Fora deste arquivo: a conversão dos números da planilha (repositório) e a ordenação dos pedidos (serviço).
"""

import pandas as pd
import pytest

from maria_cacau_backend.data_source import PaymentCols, ProductCols, SheetCols
from maria_cacau_backend.features.orders.shared import OrderMapper
from maria_cacau_backend.features.orders.shared.events import MapperEvent
from maria_cacau_backend.shared import Event, PaymentItem, ProductItem
from tests.mocks.observer import ObserverSpy


def _row(**cells: object) -> pd.Series:
    return pd.Series(cells)


def _product(
    slot: int, name: str, qty: object = 1, price: object = 0.0, total: object = 0.0
) -> dict:
    return {
        ProductCols.NAME.slot(slot): name,
        ProductCols.QTY.slot(slot): qty,
        ProductCols.PRICE.slot(slot): price,
        ProductCols.TOTAL.slot(slot): total,
    }


def _products(**cells: object) -> list[ProductItem]:
    return OrderMapper.to_model(_row(**cells)).products


class TestOrderMapperProducts:
    def test_product_fields_are_converted(self) -> None:
        """Nome sem espaços nas pontas, quantidade inteira e valores decimais."""
        # Given
        row = _row(**_product(1, "  Bolo  ", qty=2.0, price=12.5, total=25.0))

        # When
        products = OrderMapper.to_model(row).products

        # Then
        assert products == [
            ProductItem(name="Bolo", quantity=2, price=12.5, total=25.0)
        ]

    def test_empty_and_dash_names_are_skipped_and_slots_keep_order(self) -> None:
        """Vaga vazia ou "-" não vira produto; o resto mantém a ordem das vagas."""
        # Given
        row = _row(
            **_product(1, "Bolo"),
            **_product(2, "-"),
            **_product(3, "  "),
            **_product(4, "Ovo", qty=3),
        )

        # When
        products = OrderMapper.to_model(row).products

        # Then
        assert [(p.name, p.quantity) for p in products] == [("Bolo", 1), ("Ovo", 3)]

    def test_missing_quantity_counts_as_zero(self) -> None:
        """Nome preenchido sem quantidade fica com quantidade zero."""
        # Given
        row = _row(**{ProductCols.NAME.slot(1): "Bolo"})

        # When
        products = OrderMapper.to_model(row).products

        # Then
        assert [(p.name, p.quantity, p.price, p.total) for p in products] == [
            ("Bolo", 0, 0.0, 0.0)
        ]

    def test_only_the_seven_slots_are_read(self) -> None:
        """Um oitavo produto na planilha é ignorado."""
        # Given
        row = _row(**_product(7, "Sete"), **_product(8, "Oito"))

        # When
        products = OrderMapper.to_model(row).products

        # Then
        assert [p.name for p in products] == ["Sete"]


class TestOrderMapperProductsNote:
    def test_note_adds_to_the_product_with_the_same_name_ignoring_case(self) -> None:
        """ "12 BOLO" soma ao "Bolo" já listado, que mantém a grafia."""
        # Given
        row = _row(
            **_product(1, "Bolo", qty=30), **{SheetCols.PRODUCTS_NOTE: "12 BOLO"}
        )

        # When
        products = OrderMapper.to_model(row).products

        # Then
        assert [(p.name, p.quantity) for p in products] == [("Bolo", 42)]

    def test_note_creates_new_products_with_zero_price(self) -> None:
        """Item novo entra no fim da lista, sem preço."""
        # Given
        row = _row(**_product(1, "Bolo"), **{SheetCols.PRODUCTS_NOTE: "12 Trufa"})

        # When
        products = OrderMapper.to_model(row).products

        # Then
        assert products[1] == ProductItem(
            name="Trufa", quantity=12, price=0.0, total=0.0
        )

    def test_note_separators_and_repeated_items(self) -> None:
        """Separador // com ou sem espaços; o mesmo item novo duas vezes vira um só, somado."""
        # Given
        row = _row(**{SheetCols.PRODUCTS_NOTE: "13 Trufa//12 trufa  //  1 Ovo"})

        # When
        products = OrderMapper.to_model(row).products

        # Then
        assert [(p.name, p.quantity) for p in products] == [("Trufa", 25), ("Ovo", 1)]

    @pytest.mark.parametrize(
        "note", ["", "-", "   ", "Bolo", "x2 Bolo", "2x Bolo", "2", "// //"]
    )
    def test_note_outside_the_format_is_ignored(self, note: str) -> None:
        """Sem "quantidade nome" nada é acrescentado."""
        # Given
        row = _row(**_product(1, "Ovo"), **{SheetCols.PRODUCTS_NOTE: note})

        # When
        products = OrderMapper.to_model(row).products

        # Then
        assert [(p.name, p.quantity) for p in products] == [("Ovo", 1)]

    def test_a_valid_item_is_kept_next_to_an_invalid_one(self) -> None:
        """O item fora do formato não derruba o vizinho válido."""
        # Given
        row = _row(**{SheetCols.PRODUCTS_NOTE: "Bolo // 25 Ovo"})

        # When
        products = OrderMapper.to_model(row).products

        # Then
        assert [(p.name, p.quantity) for p in products] == [("Ovo", 25)]

    def test_a_slash_inside_the_name_is_not_a_separator(self) -> None:
        """Uma barra só ("1/2") faz parte do nome do produto."""
        # Given
        row = _row(**{SheetCols.PRODUCTS_NOTE: "2 Bolo 1/2 // 10 Ovo"})

        # When
        products = OrderMapper.to_model(row).products

        # Then
        assert [(p.name, p.quantity) for p in products] == [
            ("Bolo 1/2", 2),
            ("Ovo", 10),
        ]

    def test_note_text_is_kept_in_the_order(self) -> None:
        """O texto original do campo continua no pedido; vazio vira `None`."""
        # Given
        with_note = _row(**{SheetCols.PRODUCTS_NOTE: "2 Ovo"})
        without = _row()

        # When
        kept, missing = (
            OrderMapper.to_model(with_note).products_note,
            OrderMapper.to_model(without).products_note,
        )

        # Then
        assert (kept, missing) == ("2 Ovo", None)

    @pytest.mark.parametrize(
        ("note", "expected"),
        [
            ("", None),
            ("-", "-"),
            ("2 Ovo", "2 Ovo"),
            ("12 Trufa // 3 Ovo", "12 Trufa // 3 Ovo"),
        ],
    )
    def test_products_note_field_of_the_order(
        self, note: str, expected: str | None
    ) -> None:
        """O texto vai ao pedido como está; só o vazio vira `None` e `-` é texto."""
        # Given
        row = _row(**{SheetCols.PRODUCTS_NOTE: note})

        # When
        order = OrderMapper.to_model(row)

        # Then
        assert order.products_note == expected

    @pytest.mark.parametrize("note", ["", "-"])
    def test_empty_or_dash_note_adds_nothing_and_logs_nothing(
        self, observer: ObserverSpy, note: str
    ) -> None:
        """Sem nota, ou com o traço de "nada", não há item novo nem evento."""
        # Given
        row = _row(**_product(1, "Ovo"), **{SheetCols.PRODUCTS_NOTE: note})

        # When
        products = OrderMapper.to_model(row).products

        # Then
        assert [(p.name, p.quantity) for p in products] == [("Ovo", 1)]
        assert observer.calls == []

    def test_normal_note_adds_its_items(self) -> None:
        """Nota no formato "quantidade nome" acrescenta os itens, na ordem."""
        # Given
        row = _row(
            **_product(1, "Ovo", qty=2),
            **{SheetCols.PRODUCTS_NOTE: "12 Trufa // 3 Bolo"},
        )

        # When
        products = OrderMapper.to_model(row).products

        # Then
        assert [(p.name, p.quantity) for p in products] == [
            ("Ovo", 2),
            ("Trufa", 12),
            ("Bolo", 3),
        ]

    def test_ignored_fragments_are_logged_by_count_only(
        self, observer: ObserverSpy
    ) -> None:
        """Dois itens fora do formato: o log leva `ignored=2` e nenhum trecho do texto."""
        # Given
        row = _row(
            **{SheetCols.PRODUCTS_NOTE: "Bolo da Maria // 25 Ovo // 11999990000"}
        )

        # When
        products = OrderMapper.to_model(row).products

        # Then
        assert [(p.name, p.quantity) for p in products] == [("Ovo", 25)]
        assert observer.calls == [(MapperEvent.PRODUCTS_NOTE_IGNORED, {"ignored": 2})]
        assert "Maria" not in repr(observer.calls) and "1199999" not in repr(
            observer.calls
        )

    def test_note_fully_parsed_logs_nothing(self, observer: ObserverSpy) -> None:
        """Sem fragmento ignorado não há evento."""
        # Given
        row = _row(**{SheetCols.PRODUCTS_NOTE: "13 Trufa // 1 Ovo // "})

        # When
        OrderMapper.to_model(row)

        # Then
        assert observer.calls == []


class TestOrderMapperFinancial:
    def test_amounts_and_subtotal(self) -> None:
        """Subtotal é a soma dos totais dos produtos; o resto vem das colunas."""
        # Given
        row = _row(
            **_product(1, "Bolo", qty=3, price=8.0, total=24.0),
            **_product(2, "Ovo", qty=2, price=5.25, total=10.5),
            **{
                SheetCols.TOTAL: 40.0,
                SheetCols.DISCOUNT: 2.0,
                SheetCols.SHIPPING: 6.5,
                SheetCols.AMOUNT_PENDENT: 12.0,
                SheetCols.PAY_ON_PICKUP: 1,
            },
        )

        # When
        financial = OrderMapper.to_model(row).financial

        # Then
        assert (
            financial.subtotal,
            financial.total,
            financial.discount,
            financial.shipping,
            financial.amount_pendent,
            financial.pay_on_pickup,
        ) == (34.5, 40.0, 2.0, 6.5, 12.0, True)

    def test_note_items_do_not_change_the_subtotal(self) -> None:
        """Produto vindo do "Outro Espec." não tem valor e não mexe no subtotal."""
        # Given
        row = _row(
            **_product(1, "Bolo", qty=4, price=6.0, total=24.0),
            **{SheetCols.PRODUCTS_NOTE: "13 Ovo"},
        )

        # When
        financial = OrderMapper.to_model(row).financial

        # Then
        assert financial.subtotal == 24.0

    def test_empty_amounts_are_zero_and_pickup_is_false(self) -> None:
        """Sem valores a linha tem zeros e "retira" falso."""
        # Given
        row = _row()

        # When
        financial = OrderMapper.to_model(row).financial

        # Then
        assert (
            financial.total,
            financial.discount,
            financial.shipping,
            financial.amount_pendent,
            financial.pay_on_pickup,
            financial.payments,
        ) == (0.0, 0.0, 0.0, 0.0, False, [])

    def test_pickup_zero_is_false(self) -> None:
        """Zero numérico em "vai pagar retira" é falso."""
        # Given
        row = _row(**{SheetCols.PAY_ON_PICKUP: 0.0})

        # When
        financial = OrderMapper.to_model(row).financial

        # Then
        assert financial.pay_on_pickup is False


class TestOrderMapperPayments:
    @staticmethod
    def _payment(
        slot: int,
        amount: float,
        date: str = "10/12/2026",
        kind: str = "Pix",
        confirmed: str = "",
    ) -> dict:
        return {
            PaymentCols.AMOUNT.slot(slot): amount,
            PaymentCols.DATE.slot(slot): date,
            PaymentCols.TYPE.slot(slot): kind,
            PaymentCols.CONFIRMED.slot(slot): confirmed,
        }

    def test_payment_fields_and_installment_number(self) -> None:
        """A parcela guarda o número da vaga, mesmo com a vaga anterior vazia."""
        # Given
        row = _row(**self._payment(2, 30.0, "11/12/2026", "Cartão", "TRUE"))

        # When
        payments = OrderMapper.to_model(row).financial.payments

        # Then
        assert payments == [
            PaymentItem(
                installment=2,
                date="11/12/2026",
                amount=30.0,
                type="Cartão",
                confirmed=True,
            )
        ]

    @pytest.mark.parametrize(
        ("raw", "confirmed"),
        [
            ("TRUE", True),
            ("true", True),
            ("VERDADEIRO", True),
            ("verdadeiro", True),
            ("1", True),
            ("FALSE", False),
            ("FALSO", False),
            ("0", False),
            ("", False),
            ("sim", False),
        ],
    )
    def test_confirmation_spellings(self, raw: str, confirmed: bool) -> None:
        """Só TRUE, VERDADEIRO e 1 (em qualquer caixa) confirmam."""
        # Given
        row = _row(**self._payment(1, 10.0, confirmed=raw))

        # When
        payments = OrderMapper.to_model(row).financial.payments

        # Then
        assert payments[0].confirmed is confirmed

    @pytest.mark.parametrize("amount", [0.0, -5.0])
    def test_zero_or_negative_amount_is_not_a_payment(self, amount: float) -> None:
        """Parcela sem valor positivo não aparece."""
        # Given
        row = _row(**self._payment(1, amount), **self._payment(2, 8.0))

        # When
        payments = OrderMapper.to_model(row).financial.payments

        # Then
        assert [(p.installment, p.amount) for p in payments] == [(2, 8.0)]

    def test_only_the_six_slots_are_read(self) -> None:
        """Uma sétima parcela é ignorada."""
        # Given
        row = _row(**self._payment(6, 1.0), **self._payment(7, 2.0))

        # When
        payments = OrderMapper.to_model(row).financial.payments

        # Then
        assert [p.installment for p in payments] == [6]


class TestOrderMapperOptionalFields:
    def test_identification(self) -> None:
        """Número, origem e código do Tiny como inteiro."""
        # Given
        row = _row(
            **{
                SheetCols.ORDER: "26766,0",
                SheetCols.SOURCE: "Instagram",
                SheetCols.TINY: "12345",
            }
        )

        # When
        order = OrderMapper.to_model(row)

        # Then
        assert (order.number, order.source, order.tiny_code) == (
            "26766,0",
            "Instagram",
            12345,
        )

    @pytest.mark.parametrize("tiny", ["", 0, None])
    def test_empty_tiny_code_is_none(self, tiny: object) -> None:
        """Código vazio ou zero vira `None`."""
        # Given
        row = _row(**{SheetCols.TINY: tiny})

        # When
        order = OrderMapper.to_model(row)

        # Then
        assert order.tiny_code is None

    def test_customer_fields(self) -> None:
        """Cada campo do comprador vem da coluna certa."""
        # Given
        row = _row(
            **{
                SheetCols.CUSTOMER_NAME: "Ana",
                SheetCols.CUSTOMER_RELATIONSHIP: "Mãe",
                SheetCols.CUSTOMER_PHONE: "11 9",
                SheetCols.CUSTOMER_CPF: "123.456.789-09",
                SheetCols.CUSTOMER_EMAIL: "a@b.com",
            }
        )

        # When
        customer = OrderMapper.to_model(row).customer

        # Then
        assert (
            customer.name,
            customer.relationship,
            customer.phone,
            customer.cpf,
            customer.email,
        ) == ("Ana", "Mãe", "11 9", "123.456.789-09", "a@b.com")

    def test_blank_email_is_none(self) -> None:
        """E-mail vazio vira `None`."""
        # Given
        row = _row(**{SheetCols.CUSTOMER_EMAIL: ""})

        # When
        customer = OrderMapper.to_model(row).customer

        # Then
        assert customer.email is None

    def test_receiver_name_and_gender(self) -> None:
        """Nome e sexo do presenteado vêm das colunas certas."""
        # Given
        row = _row(**{SheetCols.RECEIVER_NAME: "Davi", SheetCols.RECEIVER_GENDER: "M"})

        # When
        receiver = OrderMapper.to_model(row).receiver

        # Then
        assert (receiver.name, receiver.gender) == ("Davi", "M")

    def test_meta_is_stripped_and_blank_is_none(self) -> None:
        """Espaços ao redor saem; vazio ou só espaços vira `None`."""
        # Given
        filled = _row(
            **{SheetCols.META_STATUS: " Enviado ", SheetCols.META_SENT: " 10/12/2026 "}
        )
        blank = _row(**{SheetCols.META_STATUS: "  ", SheetCols.META_SENT: ""})

        # When
        meta_filled, meta_blank = (
            OrderMapper.to_model(filled).meta,
            OrderMapper.to_model(blank).meta,
        )

        # Then
        assert (meta_filled.status, meta_filled.sent_at) == ("Enviado", "10/12/2026")
        assert (meta_blank.status, meta_blank.sent_at) == (None, None)

    @pytest.mark.parametrize(
        ("kind", "event"),
        [
            ("Aniversário", Event(type="Aniversário", date="10/12/2026")),
            ("-", None),
            ("", None),
        ],
    )
    def test_event_only_with_a_real_type(self, kind: str, event: Event | None) -> None:
        """Tipo vazio ou "-" significa sem evento."""
        # Given
        row = _row(**{SheetCols.EVENT_TYPE: kind, SheetCols.EVENT_DATE: "10/12/2026"})

        # When
        receiver = OrderMapper.to_model(row).receiver

        # Then
        assert receiver.event == event

    def test_customization(self) -> None:
        """Os quatro campos de personalização vêm das colunas certas."""
        # Given
        row = _row(
            **{
                SheetCols.LABEL_NAME: "L",
                SheetCols.LABEL_THEME: "T",
                SheetCols.BOX_NAME: "B",
                SheetCols.BOX_ART: "A",
            }
        )

        # When
        custom = OrderMapper.to_model(row).customization

        # Then
        assert (
            custom.label_name,
            custom.label_theme,
            custom.box_name,
            custom.box_art,
        ) == ("L", "T", "B", "A")


class TestOrderMapperDelivery:
    def test_delivery_fields(self) -> None:
        """Data, tipo, destinatário e observações com valores diferentes em cada campo."""
        # Given
        row = _row(
            **{
                SheetCols.DELIVERY_DATE: "10/12/2026",
                SheetCols.DELIVERY_TYPE: "Motoboy",
                SheetCols.DELIVERY_RECEIVER_NAME: "Bia",
                SheetCols.FACTORY_NOTES: "frágil",
                SheetCols.MOTOBOY_INFO: "portaria",
            }
        )

        # When
        delivery = OrderMapper.to_model(row).delivery

        # Then
        assert (
            delivery.date,
            delivery.type,
            delivery.receiver_name,
            delivery.factory_notes,
            delivery.motoboy_info,
        ) == ("10/12/2026", "Motoboy", "Bia", "frágil", "portaria")

    def test_blank_notes_are_none(self) -> None:
        """Observações vazias viram `None`."""
        # Given
        row = _row(**{SheetCols.FACTORY_NOTES: "", SheetCols.MOTOBOY_INFO: ""})

        # When
        delivery = OrderMapper.to_model(row).delivery

        # Then
        assert (delivery.factory_notes, delivery.motoboy_info) == (None, None)

    @pytest.mark.parametrize(
        "cells",
        [
            {SheetCols.ADDRESS_STREET: "Rua A"},
            {SheetCols.ADDRESS_ZIP: "01001000"},
        ],
    )
    def test_address_exists_with_street_or_zip_alone(self, cells: dict) -> None:
        """Rua sozinha ou CEP sozinho já formam o endereço."""
        # Given
        row = _row(**cells)

        # When
        address = OrderMapper.to_model(row).delivery.address

        # Then
        assert address is not None

    def test_address_is_none_without_street_and_zip(self) -> None:
        """Só bairro e cidade não bastam."""
        # Given
        row = _row(
            **{
                SheetCols.ADDRESS_CITY: "São Paulo",
                SheetCols.ADDRESS_NEIGHBORHOOD: "Centro",
            }
        )

        # When
        address = OrderMapper.to_model(row).delivery.address

        # Then
        assert address is None

    def test_address_fields_and_blank_complement(self) -> None:
        """Cada campo do endereço; complemento vazio vira `None`."""
        # Given
        row = _row(
            **{
                SheetCols.ADDRESS_STREET: "Rua A",
                SheetCols.ADDRESS_ZIP: "01001000",
                SheetCols.ADDRESS_NEIGHBORHOOD: "Centro",
                SheetCols.ADDRESS_CITY: "São Paulo",
                SheetCols.ADDRESS_COMPLEMENT: "",
            }
        )
        with_complement = _row(
            **{SheetCols.ADDRESS_STREET: "Rua A", SheetCols.ADDRESS_COMPLEMENT: "ap 3"}
        )

        # When
        address = OrderMapper.to_model(row).delivery.address

        # Then
        assert (
            address.street,
            address.zip,
            address.neighborhood,
            address.city,
            address.complement,
        ) == ("Rua A", "01001000", "Centro", "São Paulo", None)
        assert (
            OrderMapper.to_model(with_complement).delivery.address.complement == "ap 3"
        )
