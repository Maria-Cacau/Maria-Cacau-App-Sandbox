"""Mapeamento da planilha: títulos de coluna, aba, apelidos e colunas graváveis.

Cenários:
- cada coluna fixa de `SheetCols` tem o título literal da planilha (a planilha é editada à mão: trocar
  um título quebra a leitura), sem repetir título;
- as colunas dos slots de produto e de pagamento montam o título com o número da parcela, de 1 ao
  último slot; o número de slots é 7 e 6;
- aba `Cadastro`; título alternativo `data postagem` vale a coluna `data`; só as duas colunas do Meta
  são graváveis.

Fora deste arquivo: como o leitor usa os títulos (`test_viewmodel.py`).
"""

import pytest

from maria_cacau_backend.data_source.sheet_mapper import (
    COLUMN_ALIASES,
    PAYMENT_SLOTS,
    PRODUCT_SLOTS,
    WRITABLE_COLS,
    PaymentCols,
    ProductCols,
    SheetCols,
    SheetTabs,
)

TITLES = {
    "ORDER": "pedido",
    "SOURCE": "como conheceu",
    "TINY": "tiny",
    "CUSTOMER_NAME": "nome comprador",
    "CUSTOMER_RELATIONSHIP": "parentesco",
    "CUSTOMER_PHONE": "tel",
    "CUSTOMER_CPF": "cpf",
    "CUSTOMER_EMAIL": "email",
    "RECEIVER_NAME": "nome bebe/presenteado",
    "RECEIVER_GENDER": "sexo",
    "EVENT_TYPE": "evento",
    "EVENT_DATE": "data evento",
    "LABEL_NAME": "nome da etiqueta",
    "LABEL_THEME": "etiqueta /tema",
    "BOX_NAME": "nome na caixa",
    "BOX_ART": "arte/tecido da caixa",
    "DISCOUNT": "desconto",
    "SHIPPING": "$frete",
    "TOTAL": "total",
    "AMOUNT_PENDENT": "quanto falta pagar?",
    "PAY_ON_PICKUP": "vai pagar retira",
    "PRODUCTS_NOTE": "outro espec.",
    "DELIVERY_DATE": "data",
    "DELIVERY_TYPE": "modalidade",
    "DELIVERY_RECEIVER_NAME": "destinatário",
    "ADDRESS_STREET": "rua",
    "ADDRESS_COMPLEMENT": "compl.",
    "ADDRESS_NEIGHBORHOOD": "bairro",
    "ADDRESS_CITY": "cidade",
    "ADDRESS_ZIP": "cep",
    "FACTORY_NOTES": "obs fábrica",
    "MOTOBOY_INFO": "info motoboy",
    "META_STATUS": "meta status",
    "META_SENT": "meta dt envio",
}


class TestSheetCols:
    @pytest.mark.parametrize(("name", "title"), TITLES.items(), ids=TITLES.keys())
    def test_column_title_is_the_literal_one(self, name: str, title: str) -> None:
        """O título que o leitor procura é o escrito na planilha."""
        # Given / When
        column = SheetCols[name]

        # Then
        assert column == title

    def test_no_column_is_missing_from_the_table(self) -> None:
        """Coluna nova sem título literal aqui reprova."""
        # Given / When / Then
        assert {c.name for c in SheetCols} == set(TITLES)

    def test_titles_are_unique(self) -> None:
        """Dois nomes para o mesmo título confundiriam a leitura."""
        # Given / When / Then
        assert len({c.value for c in SheetCols}) == len(SheetCols)


class TestSlotColumns:
    @pytest.mark.parametrize(
        ("column", "slot", "title"),
        [
            (ProductCols.NAME, 1, "prod1"),
            (ProductCols.NAME, 7, "prod7"),
            (ProductCols.QTY, 3, "q3"),
            (ProductCols.PRICE, 2, "$unit2"),
            (ProductCols.TOTAL, 5, "valor5"),
            (ProductCols.NAME, 12, "prod12"),
            (PaymentCols.DATE, 1, "data 1ªpgto"),
            (PaymentCols.DATE, 6, "data 6ªpgto"),
            (PaymentCols.AMOUNT, 2, "valor pg2"),
            (PaymentCols.TYPE, 3, "forma 3º pgto"),
            (PaymentCols.CONFIRMED, 4, "pagou?4 0-não 1-sim"),
        ],
    )
    def test_slot_title(self, column: str, slot: int, title: str) -> None:
        """O número do slot entra no lugar certo do título."""
        # Given / When
        result = column.slot(slot)

        # Then
        assert result == title

    def test_slot_counts(self) -> None:
        """A planilha tem 7 slots de produto e 6 de pagamento."""
        # Given / When / Then
        assert (PRODUCT_SLOTS, PAYMENT_SLOTS) == (7, 6)


class TestSheetConstants:
    def test_tab_name(self) -> None:
        """Os pedidos ficam na aba `Cadastro`."""
        # Given / When / Then
        assert SheetTabs.DATABASE == "Cadastro"

    def test_alias_points_to_the_canonical_column(self) -> None:
        """O título antigo da data vale a coluna `data`."""
        # Given / When / Then
        assert COLUMN_ALIASES == {"data postagem": "data"}

    def test_only_meta_columns_are_writable(self) -> None:
        """O app só grava o status e a data do envio à Meta."""
        # Given / When / Then
        assert frozenset({"meta status", "meta dt envio"}) == WRITABLE_COLS
