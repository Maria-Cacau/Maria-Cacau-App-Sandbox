"""`SheetNormalizer.normalize`: títulos de coluna fora do padrão chegam com o nome canônico.

Cenários:
- título alternativo conhecido ("data postagem") vira "data", mantendo o valor;
- títulos com erro conhecido da planilha ("valor pg 1", "data 6ªpgto");
- planilha com os títulos já corrigidos: a data da 3ª e a da 6ª parcela não se misturam;
- a coluna "-" depois do 3º produto vira "prod4", sem mexer nas demais;
- planilha sem "prod3": linhas devolvidas como vieram;
- lista vazia.

Fora deste arquivo: a leitura da planilha (`test_viewmodel.py`) e a conversão dos valores.
"""

from maria_cacau_backend.data_source._normalizer import SheetNormalizer


class TestSheetNormalizer:
    def test_empty_list_stays_empty(self) -> None:
        """Sem linhas não há o que renomear."""
        # Given / When
        result = SheetNormalizer.normalize([])

        # Then
        assert result == []

    def test_alias_title_becomes_canonical(self) -> None:
        """ "data postagem" é a coluna "data", com o mesmo valor, em cada linha."""
        # Given
        rows = [
            {"pedido": "90001,0", "data postagem": "07/12/2026"},
            {"pedido": "90002,0", "data postagem": "08/12/2026"},
        ]

        # When
        result = SheetNormalizer.normalize(rows)

        # Then
        assert result == [
            {"pedido": "90001,0", "data": "07/12/2026"},
            {"pedido": "90002,0", "data": "08/12/2026"},
        ]

    def test_known_title_typos_are_fixed(self) -> None:
        """O espaço a mais do 1º valor e o número trocado da 3ª data têm o nome certo na saída."""
        # Given
        rows = [
            {"valor pg 1": "25,00", "data 6ªpgto": "01/12/2026", "valor pg2": "10,00"}
        ]

        # When
        result = SheetNormalizer.normalize(rows)

        # Then
        assert result == [
            {"valor pg1": "25,00", "data 3ªpgto": "01/12/2026", "valor pg2": "10,00"}
        ]

    def test_correct_titles_are_not_overwritten(self) -> None:
        """Com a coluna da 3ª data presente, "data 6ªpgto" é mesmo a 6ª, e não apaga a 3ª."""
        # Given
        rows = [{"data 3ªpgto": "10/12/2026", "data 6ªpgto": ""}]

        # When
        result = SheetNormalizer.normalize(rows)

        # Then
        assert result == [{"data 3ªpgto": "10/12/2026", "data 6ªpgto": ""}]

    def test_column_after_product_three_becomes_product_four(self) -> None:
        """A coluna do 4º produto tem título "-" na planilha: o nome vem da posição que segue o 3º produto."""
        # Given
        rows = [
            {
                "outro": "x",
                "prod3": "Trufa",
                "q3": "2",
                "$unit3": "4,00",
                "valor3": "8,00",
                "-": "Brownie",
                "q4": "1",
            }
        ]

        # When
        result = SheetNormalizer.normalize(rows)

        # Then
        assert result == [
            {
                "outro": "x",
                "prod3": "Trufa",
                "q3": "2",
                "$unit3": "4,00",
                "valor3": "8,00",
                "prod4": "Brownie",
                "q4": "1",
            }
        ]

    def test_sheet_without_product_three_is_not_changed(self) -> None:
        """Sem "prod3" não há posição de referência: a coluna "-" continua como está."""
        # Given
        rows = [{"pedido": "90001,0", "-": "x"}]

        # When
        result = SheetNormalizer.normalize(rows)

        # Then
        assert result == [{"pedido": "90001,0", "-": "x"}]
